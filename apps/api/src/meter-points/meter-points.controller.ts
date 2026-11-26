import { Controller, Get } from '@nestjs/common';
import { ApiTags } from '@nestjs/swagger';
import type { MeterPointDto } from '@eg-aa/contracts';
import { Roles } from '../auth/auth.decorators.js';
import { Role } from '../auth/auth-user.js';
import { MeterPointsService } from './meter-points.service.js';

@ApiTags('meter-points')
@Controller('meter-points')
export class MeterPointsController {
  constructor(private readonly meterPoints: MeterPointsService) {}

  /** GET /api/v1/meter-points: all metering points (admins only; members will get their own). */
  @Get()
  @Roles(Role.Admin)
  findAll(): Promise<MeterPointDto[]> {
    return this.meterPoints.findAll();
  }
}
