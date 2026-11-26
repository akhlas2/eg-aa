import { Controller, Get, ServiceUnavailableException, VERSION_NEUTRAL } from '@nestjs/common';
import type { HealthStatus } from '@eg-aa/contracts';
import { Public } from '../auth/auth.decorators.js';
import { PrismaService } from '../prisma/prisma.service.js';

/**
 * Kubernetes probes, outside /api:
 * - /health (liveness): the process responds. Never checks dependencies,
 *   otherwise a database outage would make Kubernetes restart healthy pods.
 * - /ready (readiness): the database is reachable, so the pod may receive traffic.
 */
@Public()
@Controller({ version: VERSION_NEUTRAL })
export class HealthController {
  constructor(private readonly prisma: PrismaService) {}

  @Get('health')
  liveness(): HealthStatus {
    return { status: 'ok' };
  }

  @Get('ready')
  async readiness(): Promise<HealthStatus> {
    if (!(await this.prisma.isReachable())) {
      throw new ServiceUnavailableException({
        status: 'unavailable',
        checks: { database: 'down' },
      } satisfies HealthStatus);
    }
    return { status: 'ready', checks: { database: 'up' } };
  }
}
