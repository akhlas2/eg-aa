import type { components } from '@eg-aa/contracts/imc';

type Schemas = components['schemas'];
export type Allocation = Schemas['Allocation'];
export type Trade = Schemas['Trade'];
export type MarketResult = Schemas['MarketResult'];
export type Prices = Schemas['Prices'];

/**
 * How an oversupply is shared (contract v0.3.1: each platform documents its own rule).
 * - proportional: every offer gets the same share D / S (reference rule of group 1)
 * - price-rank: offers without a price expectation first, then the lowest expectation, then the
 *   earliest submission, until the demand is covered
 */
export type Rule = 'proportional' | 'price-rank';

export interface SettlementPosition {
  id: string;
  energyCommunityId: string;
  type: 'OFFER' | 'DEMAND';
  /** quantity in Wh (integer); the contract allows 3 decimals of kWh */
  quantityWh: number;
  priceExpectationEurPerKwh?: number;
  createdAt: string;
}

export interface SettlementInput {
  deliveryDate: string;
  positions: SettlementPosition[];
  prices: { buy: number; sell: number; reserve: number };
  rule: Rule;
  /** what the reserve plant can deliver, Wh; Infinity in the normal case */
  reserveCapacityWh: number;
  settledAt: string;
  ruleVersion: string;
}

export interface Settlement {
  allocations: Allocation[];
  trades: Trade[];
  result: MarketResult;
}

const kwh = (wh: number) => wh / 1000;
/** commercial rounding to 0.01 EUR (invariant 7) */
export const roundEur = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100;

const byCreated = (a: SettlementPosition, b: SettlementPosition) =>
  a.createdAt.localeCompare(b.createdAt) || a.id.localeCompare(b.id);

/**
 * Shares `totalWh` in proportion to the weights, rounded down to 1 Wh; the remainder goes in
 * steps of 1 Wh to the earliest positions (contract reference rule). Deterministic (invariant 9).
 */
export function distribute(totalWh: number, items: { pos: SettlementPosition; weight: number }[]) {
  const shares = new Map<string, number>();
  const weightSum = items.reduce((sum, item) => sum + item.weight, 0);
  if (weightSum === 0 || totalWh === 0) {
    for (const item of items) shares.set(item.pos.id, 0);
    return shares;
  }
  // nobody gets more than requested (invariant 2), so the total must fit into the weights
  if (totalWh > weightSum) throw new Error(`cannot share ${totalWh} Wh over ${weightSum} Wh`);
  let given = 0;
  for (const item of items) {
    const share = Math.floor((totalWh * item.weight) / weightSum);
    shares.set(item.pos.id, share);
    given += share;
  }
  const order = [...items].sort((a, b) => byCreated(a.pos, b.pos));
  for (let i = 0; given < totalWh; i = (i + 1) % order.length) {
    const item = order[i]!;
    const current = shares.get(item.pos.id)!;
    if (current < item.weight) {
      shares.set(item.pos.id, current + 1);
      given += 1;
    }
  }
  return shares;
}

function allocateOversupply(offers: SettlementPosition[], demandWh: number, rule: Rule) {
  if (rule === 'proportional') {
    return distribute(
      demandWh,
      offers.map((pos) => ({ pos, weight: pos.quantityWh })),
    );
  }
  const ranked = [...offers].sort((a, b) => {
    const pa = a.priceExpectationEurPerKwh ?? -1;
    const pb = b.priceExpectationEurPerKwh ?? -1;
    return pa - pb || byCreated(a, b);
  });
  const shares = new Map<string, number>();
  let left = demandWh;
  for (const offer of ranked) {
    const take = Math.min(offer.quantityWh, left);
    shares.set(offer.id, take);
    left -= take;
  }
  return shares;
}

/** Settles one daily market. Only positions passed in are considered (status CLOSED). */
export function settle(input: SettlementInput): Settlement {
  const { deliveryDate, prices, settledAt } = input;
  const offers = input.positions.filter((p) => p.type === 'OFFER').sort(byCreated);
  const demands = input.positions.filter((p) => p.type === 'DEMAND').sort(byCreated);
  const supplyWh = offers.reduce((sum, p) => sum + p.quantityWh, 0);
  const demandWh = demands.reduce((sum, p) => sum + p.quantityWh, 0);

  // offers: all used while S <= D, otherwise shared by the platform's rule (invariant 3)
  const offerShares =
    supplyWh <= demandWh
      ? new Map(offers.map((p) => [p.id, demandWh === 0 ? 0 : p.quantityWh]))
      : allocateOversupply(offers, demandWh, input.rule);
  const purchasedWh = Math.min(supplyWh, demandWh);

  // reserve covers the shortfall (invariant 4); a shortage cuts the demands pro rata (5)
  const requiredWh = Math.max(demandWh - supplyWh, 0);
  const dispatchedWh = Math.min(requiredWh, input.reserveCapacityWh);
  const soldWh = purchasedWh + dispatchedWh;
  const demandShares =
    soldWh === demandWh
      ? new Map(demands.map((p) => [p.id, p.quantityWh]))
      : distribute(
          soldWh,
          demands.map((pos) => ({ pos, weight: pos.quantityWh })),
        );
  const reserveShares = distribute(
    dispatchedWh,
    demands.map((pos) => ({ pos, weight: demandShares.get(pos.id) ?? 0 })),
  );

  const allocations: Allocation[] = [];
  const trades: Trade[] = [];
  const trade = (
    pos: SettlementPosition,
    direction: Trade['direction'],
    wh: number,
    fromReserve: boolean,
  ) => {
    const price = direction === 'PLATFORM_BUYS' ? prices.buy : prices.sell;
    trades.push({
      id: `${deliveryDate}-T${String(trades.length + 1).padStart(3, '0')}`,
      deliveryDate,
      intervalStart: null,
      positionId: pos.id,
      energyCommunityId: pos.energyCommunityId,
      direction,
      fromReserve,
      quantityKwh: kwh(wh),
      priceEurPerKwh: price,
      amountEur: roundEur(kwh(wh) * price),
      createdAt: settledAt,
    });
  };

  for (const offer of offers) {
    const wh = offerShares.get(offer.id) ?? 0;
    allocations.push({
      deliveryDate,
      intervalStart: null,
      positionId: offer.id,
      energyCommunityId: offer.energyCommunityId,
      type: 'OFFER',
      requestedKwh: kwh(offer.quantityWh),
      allocatedKwh: kwh(wh),
      reason:
        demandWh === 0
          ? 'NOT_NEEDED'
          : wh === offer.quantityWh
            ? 'FULLY_ALLOCATED'
            : wh === 0
              ? 'NOT_ALLOCATED'
              : 'PARTIALLY_ALLOCATED',
    });
    if (wh > 0) trade(offer, 'PLATFORM_BUYS', wh, false); // no trade for 0 kWh
  }
  for (const demand of demands) {
    const wh = demandShares.get(demand.id) ?? 0;
    const fromReserve = reserveShares.get(demand.id) ?? 0;
    allocations.push({
      deliveryDate,
      intervalStart: null,
      positionId: demand.id,
      energyCommunityId: demand.energyCommunityId,
      type: 'DEMAND',
      requestedKwh: kwh(demand.quantityWh),
      allocatedKwh: kwh(wh),
      reason: wh === demand.quantityWh ? 'FULLY_ALLOCATED' : 'RESERVE_SHORTAGE',
    });
    if (wh - fromReserve > 0) trade(demand, 'PLATFORM_SELLS', wh - fromReserve, false);
    if (fromReserve > 0) trade(demand, 'PLATFORM_SELLS', fromReserve, true);
  }

  const sum = (direction: Trade['direction']) =>
    trades.filter((t) => t.direction === direction).reduce((s, t) => s + t.amountEur, 0);
  const purchaseCostEur = roundEur(sum('PLATFORM_BUYS'));
  const salesRevenueEur = roundEur(sum('PLATFORM_SELLS'));
  const reserveCostEur = roundEur(kwh(dispatchedWh) * prices.reserve);
  const reserveStatus =
    requiredWh === 0
      ? 'NOT_NEEDED'
      : dispatchedWh === requiredWh
        ? 'COVERED'
        : dispatchedWh > 0
          ? 'PARTIAL'
          : 'UNAVAILABLE';

  return {
    allocations,
    trades,
    result: {
      deliveryDate,
      resolution: 'DAY',
      status: 'SETTLED',
      settledAt,
      ruleVersion: input.ruleVersion,
      totalOfferedKwh: kwh(supplyWh),
      totalDemandKwh: kwh(demandWh),
      totalPurchasedKwh: kwh(purchasedWh),
      totalSoldKwh: kwh(soldWh),
      reserve: {
        deliveryDate,
        status: reserveStatus,
        requiredKwh: kwh(requiredWh),
        dispatchedKwh: kwh(dispatchedWh),
        priceEurPerKwh: prices.reserve,
        costEur: reserveCostEur,
      },
      prices: {
        deliveryDate,
        buyPriceEurPerKwh: purchasedWh > 0 ? prices.buy : null,
        sellPriceEurPerKwh: soldWh > 0 ? prices.sell : null,
        reservePriceEurPerKwh: dispatchedWh > 0 ? prices.reserve : null,
      },
      purchaseCostEur,
      salesRevenueEur,
      marginEur: roundEur(salesRevenueEur - purchaseCostEur - reserveCostEur),
    },
  };
}
