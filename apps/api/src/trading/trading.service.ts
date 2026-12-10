import { Injectable, Logger } from '@nestjs/common';
import { AuditService, type AuditOutcome } from '../audit/audit.service.js';
import { fromDbDate, toDbDate } from '../common/delivery-day.js';
import { PartnerError } from '../common/partner-http.js';
import type { Position as PositionRow, Prisma } from '../generated/prisma/client.js';
import { PrismaService } from '../prisma/prisma.service.js';
import { ImcClient, type Market, type Position } from './imc.client.js';
import { nextAction } from './trading-rules.js';

/**
 * Trading job (D16, D21, D22): submits the stored position to the configured platform, corrects
 * it while the market is open, and stores allocation and trades after settlement. It holds the
 * IMC key only. Safe to rerun: every step depends only on the stored state and the platform's.
 */
@Injectable()
export class TradingService {
  private readonly logger = new Logger(TradingService.name);

  constructor(
    private readonly imc: ImcClient,
    private readonly prisma: PrismaService,
    private readonly audit: AuditService,
  ) {}

  /** One delivery day, or every position that is not final yet. */
  async run(deliveryDay?: Temporal.PlainDate): Promise<void> {
    if (!this.imc.configured) throw new Error('IMC is not configured (IMC_BASE_URL, IMC_API_KEY)');
    const positions = deliveryDay
      ? await this.prisma.position.findMany({ where: { deliveryDay: toDbDate(deliveryDay) } })
      : await this.prisma.position.findMany({
          where: { state: { in: ['PLANNED', 'SUBMITTED', 'CLOSED'] } },
          orderBy: { deliveryDay: 'asc' },
        });
    if (positions.length === 0) {
      this.logger.log(
        { deliveryDay: deliveryDay?.toString() ?? 'all open' },
        'no position to trade; run forecast-position first',
      );
      return;
    }
    let failed = 0;
    for (const position of positions) {
      try {
        await this.process(position);
      } catch (error) {
        failed += 1;
        this.logger.error(
          { deliveryDay: fromDbDate(position.deliveryDay).toString(), err: error },
          'trading step failed',
        );
      }
    }
    if (failed > 0)
      throw new Error(`${failed} of ${positions.length} positions failed; the next run retries`);
  }

  private async process(row: PositionRow): Promise<void> {
    const day = fromDbDate(row.deliveryDay).toString();
    let position = row;
    if (position.platform !== this.imc.platform) {
      if (position.platformPositionId) {
        throw new Error(
          `position ${day} is at platform ${position.platform}, this job is configured for ${this.imc.platform}`,
        );
      }
      position = await this.update(position, { platform: this.imc.platform });
    }

    const market = await this.imc.market(day);
    const action = nextAction(
      {
        state: position.state,
        platformPositionId: position.platformPositionId,
        quantityKwh: position.quantityKwh.toFixed(3),
        submittedKwh: position.submittedKwh?.toFixed(3) ?? null,
      },
      market,
      Temporal.Now.instant(),
    );
    this.logger.log(
      {
        deliveryDay: day,
        state: position.state,
        market: market?.status ?? 'none',
        action: action.kind,
      },
      'trading step',
    );

    switch (action.kind) {
      case 'none':
        return;
      case 'submit':
        return this.submit(position, day, market!);
      case 'correct':
        return this.correct(position, day);
      case 'refresh':
        return this.refresh(position, day);
      case 'wait-settlement':
        await this.update(position, { state: 'CLOSED', platformStatus: market!.status });
        return;
      case 'fetch-results':
        return this.fetchResults(position, day);
      case 'fail':
        await this.update(position, { state: 'FAILED', lastError: action.reason });
        await this.record('TRADING_FAILED', 'FAILED', day, { reason: action.reason });
        return;
    }
  }

  private async submit(position: PositionRow, day: string, market: Market) {
    try {
      const submitted = await this.imc.submitPosition(
        {
          deliveryDate: day,
          type: position.decision as 'OFFER' | 'DEMAND',
          quantityKwh: Number(position.quantityKwh),
        },
        position.idempotencyKey,
      );
      await this.markSubmitted(position, day, submitted, market, 'submitted');
    } catch (error) {
      if (error instanceof PartnerError && error.code === 'POSITION_ALREADY_EXISTS') {
        // An earlier answer was lost: take over our own position if it matches.
        const existing = await this.imc.findPosition(day);
        if (existing && existing.type === position.decision) {
          await this.markSubmitted(position, day, existing, market, 'adopted existing position');
          return;
        }
      }
      if (error instanceof PartnerError && !error.retryable) {
        const reason = `${error.code ?? error.status}: ${error.message}`;
        await this.update(position, {
          state: 'REJECTED',
          rejectionReason: reason,
          lastError: null,
        });
        await this.record('TRADING_SUBMIT', 'DENIED', day, {
          reason,
          idempotencyKey: position.idempotencyKey,
        });
        this.logger.warn({ deliveryDay: day, reason }, 'position rejected by the platform');
        return;
      }
      const message = error instanceof Error ? error.message : String(error);
      await this.update(position, { lastError: message });
      await this.record('TRADING_SUBMIT', 'FAILED', day, {
        error: message,
        idempotencyKey: position.idempotencyKey,
      });
      throw error;
    }
  }

  private async markSubmitted(
    position: PositionRow,
    day: string,
    submitted: Position,
    market: Market,
    note: string,
  ) {
    const rejected = submitted.status === 'REJECTED';
    await this.update(position, {
      state: rejected ? 'REJECTED' : 'SUBMITTED',
      platformPositionId: submitted.id,
      platformStatus: submitted.status,
      submittedKwh: submitted.quantityKwh,
      rejectionReason: submitted.rejectionReason ?? null,
      closesAt: new Date(market.closesAt),
      submittedAt: new Date(),
      lastError: null,
    });
    await this.record('TRADING_SUBMIT', rejected ? 'DENIED' : 'ALLOWED', day, {
      note,
      platform: position.platform,
      type: submitted.type,
      quantityKwh: submitted.quantityKwh,
      platformPositionId: submitted.id,
      idempotencyKey: position.idempotencyKey,
    });
  }

  private async correct(position: PositionRow, day: string) {
    try {
      const updated = await this.imc.updatePosition(
        position.platformPositionId!,
        Number(position.quantityKwh),
      );
      await this.update(position, {
        submittedKwh: updated.quantityKwh,
        platformStatus: updated.status,
        lastError: null,
      });
      await this.record('TRADING_CORRECT', 'ALLOWED', day, {
        from: position.submittedKwh?.toFixed(3),
        to: updated.quantityKwh,
      });
    } catch (error) {
      if (error instanceof PartnerError && !error.retryable) {
        const reason = `correction refused, the position stays as submitted: ${error.code ?? error.status}`;
        await this.update(position, { lastError: reason });
        await this.record('TRADING_CORRECT', 'DENIED', day, { reason });
        return;
      }
      await this.update(position, {
        lastError: error instanceof Error ? error.message : String(error),
      });
      throw error;
    }
  }

  private async refresh(position: PositionRow, day: string) {
    const current = await this.imc.position(position.platformPositionId!);
    if (current.status === 'REJECTED' || current.status === 'CANCELLED') {
      const reason =
        current.rejectionReason ?? `position ${current.status.toLowerCase()} at the platform`;
      await this.update(position, {
        state: current.status === 'REJECTED' ? 'REJECTED' : 'FAILED',
        platformStatus: current.status,
        rejectionReason: reason,
      });
      await this.record('TRADING_STATUS', 'DENIED', day, { status: current.status, reason });
      return;
    }
    await this.update(position, { platformStatus: current.status });
  }

  private async fetchResults(position: PositionRow, day: string) {
    const [allocations, trades] = await Promise.all([
      this.imc.allocations(day),
      this.imc.trades(day),
    ]);
    const allocation = allocations.find((a) => a.positionId === position.platformPositionId);
    if (!allocation)
      throw new PartnerError(`settled market ${day} has no allocation for our position`);
    const own = trades.filter((t) => t.positionId === position.platformPositionId);
    // threat P2: never store a result that contradicts the submission
    if (allocation.allocatedKwh > allocation.requestedKwh + 0.0005)
      throw new PartnerError(
        `allocation ${allocation.allocatedKwh} kWh above the submitted ${allocation.requestedKwh} kWh`,
      );
    const traded = own.reduce((sum, t) => sum + t.quantityKwh, 0);
    if (Math.abs(traded - allocation.allocatedKwh) > 0.0015)
      throw new PartnerError(
        `trades (${traded} kWh) do not match the allocation (${allocation.allocatedKwh} kWh)`,
      );

    await this.prisma.$transaction([
      this.prisma.trade.createMany({
        data: own.map((t) => ({
          positionId: position.id,
          platform: position.platform,
          platformTradeId: t.id,
          direction: t.direction,
          fromReserve: t.fromReserve,
          quantityKwh: t.quantityKwh,
          priceEurPerKwh: t.priceEurPerKwh,
          amountEur: t.amountEur,
          tradedAt: new Date(t.createdAt),
        })),
        skipDuplicates: true,
      }),
      this.prisma.position.update({
        where: { id: position.id },
        data: {
          state: 'SETTLED',
          platformStatus: 'PROCESSED',
          allocatedKwh: allocation.allocatedKwh,
          allocationReason: allocation.reason,
          settledAt: new Date(),
          lastError: null,
        },
      }),
    ]);
    const amountEur = Math.round(own.reduce((sum, t) => sum + t.amountEur, 0) * 100) / 100;
    await this.record('TRADING_SETTLED', 'ALLOWED', day, {
      allocatedKwh: allocation.allocatedKwh,
      reason: allocation.reason,
      trades: own.length,
      amountEur,
    });
    this.logger.log(
      {
        deliveryDay: day,
        allocatedKwh: allocation.allocatedKwh,
        reason: allocation.reason,
        trades: own.length,
        amountEur,
      },
      'results stored',
    );
  }

  private update(position: PositionRow, data: Prisma.PositionUpdateInput) {
    return this.prisma.position.update({ where: { id: position.id }, data });
  }

  private record(
    action: string,
    outcome: AuditOutcome,
    day: string,
    details: Prisma.InputJsonValue,
  ) {
    return this.audit.record({
      action,
      outcome,
      actor: 'job:trading',
      target: `position ${day}`,
      details,
    });
  }
}
