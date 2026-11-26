import { Injectable, Logger } from '@nestjs/common';
import type { Prisma } from '../generated/prisma/client.js';
import { PrismaService } from '../prisma/prisma.service.js';

export type AuditOutcome = 'ALLOWED' | 'DENIED' | 'FAILED';

export interface AuditEntry {
  action: string;
  outcome: AuditOutcome;
  actor?: string;
  target?: string;
  requestId?: string;
  details?: Prisma.InputJsonValue;
}

/**
 * Durable record of security-relevant and business actions (who did what, when).
 * Course requirement: access to another community's data is rejected *and* recorded.
 */
@Injectable()
export class AuditService {
  private readonly logger = new Logger(AuditService.name);

  constructor(private readonly prisma: PrismaService) {}

  async record(entry: AuditEntry): Promise<void> {
    try {
      await this.prisma.auditLog.create({ data: entry });
    } catch (error) {
      // Never let a failing audit write break the request; make it visible instead.
      this.logger.error({ err: error, action: entry.action }, 'audit log write failed');
    }
  }
}
