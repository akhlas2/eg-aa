import { OctoMeshError } from './octomesh.client.js';

/** One register of a metering point as delivered by METER_SERIES_QUERY. */
export interface OctoMeterSeries {
  rtId: string;
  obisCode: string;
  parent: {
    items: {
      rtId: string;
      meteringPointNumber: string;
      name: string;
      __typename?: string;
    }[];
  };
}

export interface MeterSeriesResponse {
  runtime: {
    basicEnergyEnergyMeasurement: {
      totalCount: number;
      pageInfo: { hasNextPage: boolean; endCursor?: string | null };
      items: OctoMeterSeries[];
    };
  };
}

export type MeterPointKind = 'CONSUMER' | 'PRODUCER';

export interface MeterPointWithSeries {
  octoRtId: string;
  meteringPointNumber: string;
  name: string;
  kind: MeterPointKind;
  series: { octoRtId: string; obisCode: string }[];
}

/**
 * Validates the anchor list (complete, one metering point per anchor) and groups it by
 * metering point. Producers have the registers G.01T / P.01T (feed-in, surplus).
 */
export function groupMeterSeries(response: MeterSeriesResponse): MeterPointWithSeries[] {
  const result = response.runtime.basicEnergyEnergyMeasurement;
  if (result.pageInfo.hasNextPage || result.items.length !== result.totalCount) {
    throw new OctoMeshError(
      `incomplete anchor list: got ${result.items.length} of ${result.totalCount}`,
    );
  }

  const byMeterPoint = new Map<string, MeterPointWithSeries>();
  for (const anchor of result.items) {
    const parents = anchor.parent.items;
    if (parents.length !== 1) {
      throw new OctoMeshError(`anchor ${anchor.rtId} has ${parents.length} metering points`);
    }
    const parent = parents[0]!;
    let entry = byMeterPoint.get(parent.rtId);
    if (!entry) {
      entry = {
        octoRtId: parent.rtId,
        meteringPointNumber: parent.meteringPointNumber,
        name: parent.name,
        kind: 'CONSUMER',
        series: [],
      };
      byMeterPoint.set(parent.rtId, entry);
    }
    entry.series.push({ octoRtId: anchor.rtId, obisCode: anchor.obisCode });
    if (parent.__typename === 'EnergyCommunityProducer' || anchor.obisCode.endsWith('G.01T')) {
      entry.kind = 'PRODUCER';
    }
  }
  return [...byMeterPoint.values()].sort((a, b) => a.name.localeCompare(b.name));
}
