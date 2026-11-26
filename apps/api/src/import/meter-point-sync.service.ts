import { Injectable, Logger } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service.js';
import { groupMeterSeries, type MeterSeriesResponse } from './octomesh/meter-series.js';
import { OctoMeshClient } from './octomesh/octomesh.client.js';
import { METER_SERIES_QUERY } from './octomesh/queries.js';

/** Mirrors the metering points and their registers from OctoMesh into the database. */
@Injectable()
export class MeterPointSyncService {
  private readonly logger = new Logger(MeterPointSyncService.name);

  constructor(
    private readonly octoMesh: OctoMeshClient,
    private readonly prisma: PrismaService,
  ) {}

  /** Returns OctoMesh anchor id → our series id, for the reading import. */
  async sync(): Promise<Map<string, string>> {
    const meterPoints = groupMeterSeries(
      await this.octoMesh.query<MeterSeriesResponse>(METER_SERIES_QUERY),
    );

    await this.prisma.$transaction(async (tx) => {
      for (const mp of meterPoints) {
        const saved = await tx.meterPoint.upsert({
          where: { octoRtId: mp.octoRtId },
          create: {
            octoRtId: mp.octoRtId,
            meteringPointNumber: mp.meteringPointNumber,
            name: mp.name,
            type: mp.kind,
          },
          update: {
            meteringPointNumber: mp.meteringPointNumber,
            name: mp.name,
            type: mp.kind,
            status: 'ACTIVE',
          },
        });
        for (const series of mp.series) {
          await tx.meterSeries.upsert({
            where: { octoRtId: series.octoRtId },
            create: {
              octoRtId: series.octoRtId,
              obisCode: series.obisCode,
              meterPointId: saved.id,
            },
            update: { obisCode: series.obisCode, meterPointId: saved.id },
          });
        }
      }
    });

    const series = await this.prisma.meterSeries.findMany({
      where: { octoRtId: { in: meterPoints.flatMap((m) => m.series.map((s) => s.octoRtId)) } },
      select: { id: true, octoRtId: true },
    });
    this.logger.log(
      { meterPoints: meterPoints.length, series: series.length },
      'metering points synced',
    );
    return new Map(series.map((s) => [s.octoRtId, s.id]));
  }
}
