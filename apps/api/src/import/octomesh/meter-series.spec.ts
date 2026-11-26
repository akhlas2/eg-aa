import { describe, expect, it } from 'vitest';
import {
  groupMeterSeries,
  type MeterSeriesResponse,
  type OctoMeterSeries,
} from './meter-series.js';

function anchor(
  rtId: string,
  obisCode: string,
  parentId: string,
  typename: string,
): OctoMeterSeries {
  return {
    rtId,
    obisCode,
    parent: {
      items: [
        {
          rtId: parentId,
          meteringPointNumber: `AT00999800000000000000000000${parentId}`,
          name: `Point ${parentId}`,
          __typename: typename,
        },
      ],
    },
  };
}

function response(items: OctoMeterSeries[], totalCount = items.length): MeterSeriesResponse {
  return {
    runtime: {
      basicEnergyEnergyMeasurement: { totalCount, pageInfo: { hasNextPage: false }, items },
    },
  };
}

describe('groupMeterSeries', () => {
  it('groups registers by metering point and detects producers', () => {
    const grouped = groupMeterSeries(
      response([
        anchor('a1', '1-1:1.9.0 G.01', '01', 'EnergyCommunityConsumer'),
        anchor('a2', '1-1:2.9.0 G.03', '01', 'EnergyCommunityConsumer'),
        anchor('a3', '1-1:2.9.0 G.01', '02', 'EnergyCommunityProducer'),
        anchor('a4', '1-1:2.9.0 G.01T', '02', 'EnergyCommunityProducer'),
        anchor('a5', '1-1:2.9.0 P.01T', '02', 'EnergyCommunityProducer'),
      ]),
    );
    expect(grouped).toHaveLength(2);
    expect(grouped[0]).toMatchObject({ octoRtId: '01', kind: 'CONSUMER' });
    expect(grouped[0]!.series).toHaveLength(2);
    expect(grouped[1]).toMatchObject({ octoRtId: '02', kind: 'PRODUCER' });
  });

  it('rejects an incomplete list', () => {
    expect(() =>
      groupMeterSeries(
        response([anchor('a1', '1-1:1.9.0 G.01', '01', 'EnergyCommunityConsumer')], 36),
      ),
    ).toThrow(/incomplete/);
  });

  it('rejects an anchor without exactly one metering point', () => {
    const orphan: OctoMeterSeries = {
      rtId: 'a1',
      obisCode: '1-1:1.9.0 G.01',
      parent: { items: [] },
    };
    expect(() => groupMeterSeries(response([orphan]))).toThrow(/0 metering points/);
  });
});
