import { Injectable } from '@nestjs/common';
import type { MeterPointDto } from '@eg-aa/contracts';
import { PrismaService } from '../prisma/prisma.service.js';

@Injectable()
export class MeterPointsService {
  constructor(private readonly prisma: PrismaService) {}

  async findAll(): Promise<MeterPointDto[]> {
    const rows = await this.prisma.meterPoint.findMany({
      include: { series: { select: { obisCode: true }, orderBy: { obisCode: 'asc' } } },
      orderBy: { name: 'asc' },
    });
    return rows.map((row) => ({
      id: row.id,
      name: row.name,
      meteringPointNumber: row.meteringPointNumber,
      type: row.type,
      status: row.status,
      registers: row.series.map((s) => s.obisCode),
    }));
  }

  // TODO(meter-points): create, update, deactivate with history (course: Zählpunktverwaltung).
}
