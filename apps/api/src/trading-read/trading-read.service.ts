import { Injectable } from '@nestjs/common';
import type { TradingDayDto } from '@eg-aa/contracts';
import { AggregationService } from '../aggregation/aggregation.service.js';
import { fromDbDate } from '../common/delivery-day.js';
import { PrismaService } from '../prisma/prisma.service.js';

const num = (value: { toNumber(): number } | null) => (value === null ? null : value.toNumber());
const iso = (value: Date | null) => (value === null ? null : value.toISOString());

/** Read side of forecast and trading for the dashboard; no partner client (D21). */
@Injectable()
export class TradingReadService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly aggregation: AggregationService,
  ) {}

  /** The latest delivery days with a position, newest first. */
  async days(limit: number): Promise<TradingDayDto[]> {
    const positions = await this.prisma.position.findMany({
      orderBy: { deliveryDay: 'desc' },
      take: limit,
      include: { forecast: true, trades: { orderBy: { platformTradeId: 'asc' } } },
    });
    if (positions.length === 0) return [];
    const days = positions.map((p) => fromDbDate(p.deliveryDay));
    const balances = await this.aggregation.dailyBalances(days[days.length - 1]!, days[0]!);
    const actual = new Map(balances.filter((b) => b.distributed).map((b) => [b.day, b.netKwh]));

    return positions.map((p) => {
      const day = fromDbDate(p.deliveryDay).toString();
      const trades = p.trades.map((t) => ({
        direction: t.direction as 'PLATFORM_BUYS' | 'PLATFORM_SELLS',
        fromReserve: t.fromReserve,
        quantityKwh: t.quantityKwh.toNumber(),
        priceEurPerKwh: t.priceEurPerKwh.toNumber(),
        amountEur: t.amountEur.toNumber(),
      }));
      // the platform buys from us (revenue) or sells to us (cost)
      const amountEur = trades.reduce(
        (sum, t) => sum + (t.direction === 'PLATFORM_BUYS' ? t.amountEur : -t.amountEur),
        0,
      );
      return {
        deliveryDay: day,
        forecast: {
          source: p.forecast.source,
          netKwh: p.forecast.netKwh.toNumber(),
          consumptionKwh: num(p.forecast.consumptionKwh),
          productionKwh: num(p.forecast.productionKwh),
          modelVersion: p.forecast.modelVersion,
          fallbackReason: p.forecast.fallbackReason,
          createdAt: p.forecast.createdAt.toISOString(),
        },
        decision: p.decision,
        quantityKwh: p.quantityKwh.toNumber(),
        state: p.state,
        platform: p.platform,
        platformStatus: p.platformStatus,
        submittedKwh: num(p.submittedKwh),
        allocatedKwh: num(p.allocatedKwh),
        allocationReason: p.allocationReason,
        rejectionReason: p.rejectionReason,
        lastError: p.lastError,
        closesAt: iso(p.closesAt),
        submittedAt: iso(p.submittedAt),
        settledAt: iso(p.settledAt),
        trades,
        amountEur: Math.round(amountEur * 100) / 100,
        actualNetKwh: actual.get(day) ?? null,
      };
    });
  }
}
