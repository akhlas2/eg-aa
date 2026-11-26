import { Controller, DefaultValuePipe, Get, ParseIntPipe, Query } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import type { ImportRunDto } from '@eg-aa/contracts';
import { Roles } from '../auth/auth.decorators.js';
import { Role } from '../auth/auth-user.js';
import { PrismaService } from '../prisma/prisma.service.js';

@ApiTags('imports')
@Controller('imports')
export class ImportController {
  constructor(private readonly prisma: PrismaService) {}

  /** GET /api/v1/imports?limit=10: latest import runs, newest first. */
  @Get()
  @Roles(Role.Admin)
  async latest(
    @Query('limit', new DefaultValuePipe(10), ParseIntPipe) limit: number,
  ): Promise<ImportRunDto[]> {
    const runs = await this.prisma.importRun.findMany({
      orderBy: { startedAt: 'desc' },
      take: Math.min(Math.max(limit, 1), 100),
    });
    return runs.map((run) => ({
      id: run.id,
      job: run.job,
      deliveryDay: run.deliveryDay.toISOString().slice(0, 10),
      status: run.status,
      startedAt: run.startedAt.toISOString(),
      finishedAt: run.finishedAt?.toISOString() ?? null,
      stats: (run.stats as ImportRunDto['stats']) ?? null,
      error: run.error,
    }));
  }
}
