import { randomUUID } from 'node:crypto';
import { Injectable, Logger } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { AggregationService } from '../aggregation/aggregation.service.js';
import { AuditService } from '../audit/audit.service.js';
import { toDbDate } from '../common/delivery-day.js';
import type { Env } from '../config/env.js';
import { AitClient } from '../forecast/ait.client.js';
import type { PositionState } from '../generated/prisma/client.js';
import { PrismaService } from '../prisma/prisma.service.js';
import {
  buildReference,
  fallbackNet,
  isPlausible,
  referenceWindow,
  type ForecastReference,
} from './forecast-rules.js';
import { decidePosition } from './position-rules.js';

/** After these states the position of a day never changes again (market closed or done). */
const FROZEN: readonly PositionState[] = ['CLOSED', 'SETTLED', 'REJECTED', 'FAILED'];

interface ForecastValues {
  source: 'AIT' | 'FALLBACK';
  requestId: string | null;
  netKwh: number;
  consumptionKwh: number | null;
  productionKwh: number | null;
  modelVersion: string | null;
  fallbackReason: string | null;
}

export interface PreparedPosition {
  deliveryDay: string;
  source: ForecastValues['source'];
  netKwh: number;
  decision: 'OFFER' | 'DEMAND' | 'NONE';
  quantityKwh: string;
  state: PositionState;
}

/**
 * Forecast-position job (D16, D21): forecast for delivery day D from AIT, or the marked fallback,
 * then exactly one position per day. It holds the AIT key only; the trading job submits the
 * stored position. Safe to rerun: a later run corrects the position until the market closes.
 */
@Injectable()
export class PositionService {
  private readonly logger = new Logger(PositionService.name);

  constructor(
    private readonly ait: AitClient,
    private readonly aggregation: AggregationService,
    private readonly prisma: PrismaService,
    private readonly audit: AuditService,
    private readonly config: ConfigService<Env, true>,
  ) {}

  async prepare(deliveryDay: Temporal.PlainDate): Promise<PreparedPosition | null> {
    const day = deliveryDay.toString();
    const existing = await this.prisma.position.findUnique({
      where: { deliveryDay: toDbDate(deliveryDay) },
    });
    if (existing && FROZEN.includes(existing.state)) {
      this.logger.log(
        { deliveryDay: day, state: existing.state },
        'position is final, not changed',
      );
      return null;
    }

    const reference = await this.reference(deliveryDay);
    const values = await this.forecast(deliveryDay, reference);
    const forecast = await this.prisma.forecast.create({
      data: { deliveryDay: toDbDate(deliveryDay), ...values },
    });

    const decision = decidePosition(values.netKwh);
    const quantityKwh = decision.kind === 'NONE' ? '0.000' : decision.quantityKwh;
    let state: PositionState = decision.kind === 'NONE' ? 'NOT_NEEDED' : 'PLANNED';
    let note: string | null = null;

    if (!existing) {
      await this.prisma.position.create({
        data: {
          deliveryDay: toDbDate(deliveryDay),
          decision: decision.kind,
          quantityKwh,
          state,
          forecastId: forecast.id,
          platform: this.config.get('IMC_PLATFORM', { infer: true }),
          idempotencyKey: randomUUID(),
        },
      });
    } else if (existing.platformPositionId && existing.decision !== decision.kind) {
      // The contract can change the quantity of a submitted position, not its type.
      state = existing.state;
      note = `decision changed from ${existing.decision} to ${decision.kind} after submission; not supported by the contract, cancel and resubmit by hand`;
      await this.prisma.position.update({ where: { id: existing.id }, data: { lastError: note } });
    } else {
      // Before submission: replace the plan. After submission: the trading job corrects the
      // quantity at the platform while the market is open (quantity_kwh differs from submitted_kwh).
      state = existing.platformPositionId ? existing.state : state;
      await this.prisma.position.update({
        where: { id: existing.id },
        data: {
          decision: decision.kind,
          quantityKwh,
          state,
          forecastId: forecast.id,
          lastError: null,
        },
      });
    }

    await this.audit.record({
      action: 'POSITION_DECIDED',
      outcome: note ? 'FAILED' : 'ALLOWED',
      actor: 'job:forecast-position',
      target: `position ${day}`,
      details: {
        deliveryDay: day,
        decision: decision.kind,
        quantityKwh,
        source: values.source,
        fallbackReason: values.fallbackReason,
        note,
      },
    });
    const prepared: PreparedPosition = {
      deliveryDay: day,
      source: values.source,
      netKwh: values.netKwh,
      decision: decision.kind,
      quantityKwh,
      state,
    };
    this.logger.log({ ...prepared, fallbackReason: values.fallbackReason }, 'position prepared');
    return prepared;
  }

  private async reference(deliveryDay: Temporal.PlainDate): Promise<ForecastReference> {
    const window = referenceWindow(deliveryDay);
    const [lastYear, recent] = await Promise.all([
      this.aggregation.dailyBalances(window.lastYear, window.lastYear),
      this.aggregation.dailyBalances(window.recentFrom, window.recentTo),
    ]);
    return buildReference(deliveryDay, [...lastYear, ...recent]);
  }

  private async forecast(
    deliveryDay: Temporal.PlainDate,
    reference: ForecastReference,
  ): Promise<ForecastValues> {
    let fallbackReason: string;
    let requestId: string | null = null;
    if (!this.ait.configured) {
      fallbackReason = 'AIT not configured';
    } else {
      requestId = randomUUID();
      try {
        const result = await this.ait.requestForecast(deliveryDay, requestId);
        if (isPlausible(result.netKwh, reference)) {
          return {
            source: 'AIT',
            requestId,
            netKwh: result.netKwh,
            consumptionKwh: result.consumptionKwh,
            productionKwh: result.productionKwh,
            modelVersion: result.modelVersion,
            fallbackReason: null,
          };
        }
        fallbackReason = `AIT forecast implausible: net ${result.netKwh} kWh, reference ${fallbackNet(reference)} kWh`;
      } catch (error) {
        fallbackReason = `AIT unavailable: ${error instanceof Error ? error.message : String(error)}`;
      }
    }

    const net = fallbackNet(reference);
    if (net === null)
      throw new Error(
        `no forecast for ${deliveryDay.toString()}: ${fallbackReason}, and no reference data for the fallback`,
      );
    this.logger.warn(
      { deliveryDay: deliveryDay.toString(), fallbackReason, netKwh: net },
      'using fallback forecast',
    );
    return {
      source: 'FALLBACK',
      requestId,
      netKwh: net,
      consumptionKwh: null,
      productionKwh: null,
      modelVersion:
        reference.sameDayLastYear !== null ? 'fallback-same-day-last-year' : 'fallback-recent-mean',
      fallbackReason,
    };
  }
}
