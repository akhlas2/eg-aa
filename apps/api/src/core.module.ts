import { Module } from '@nestjs/common';
import { ConfigModule, ConfigService } from '@nestjs/config';
import { LoggerModule } from 'nestjs-pino';
import { AuditModule } from './audit/audit.module.js';
import { validateEnv, type Env } from './config/env.js';
import { loggerOptions } from './config/logger.js';
import { PrismaModule } from './prisma/prisma.module.js';

/** Shared infrastructure for both the HTTP server and the scheduled jobs. */
@Module({
  imports: [
    ConfigModule.forRoot({ isGlobal: true, cache: true, validate: validateEnv }),
    LoggerModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService<Env, true>) =>
        loggerOptions({
          LOG_LEVEL: config.get('LOG_LEVEL', { infer: true }),
          LOG_FORMAT: config.get('LOG_FORMAT', { infer: true }),
        }),
    }),
    PrismaModule,
    AuditModule,
  ],
})
export class CoreModule {}
