import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { Module } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { ServeStaticModule } from '@nestjs/serve-static';
import { AggregationModule } from './aggregation/aggregation.module.js';
import { AuthModule } from './auth/auth.module.js';
import type { Env } from './config/env.js';
import { CoreModule } from './core.module.js';
import { HealthModule } from './health/health.module.js';
import { ImportModule } from './import/import.module.js';
import { MeterPointsModule } from './meter-points/meter-points.module.js';
import { TradingReadModule } from './trading-read/trading-read.module.js';

/**
 * Root module of the HTTP server: API, health checks and the built dashboard.
 * It loads no AIT or IMC client: those run in the jobs only (D21).
 */
@Module({
  imports: [
    CoreModule,
    // Serves the dashboard build (apps/web/dist, copied to ./public in the image).
    // In development the folder does not exist and Vite serves the dashboard instead.
    ServeStaticModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService<Env, true>) => {
        const rootPath =
          config.get('PUBLIC_DIR', { infer: true }) ?? join(import.meta.dirname, '..', 'public');
        return existsSync(rootPath)
          ? [{ rootPath, exclude: ['/api/{*path}', '/health', '/ready'] }]
          : [];
      },
    }),
    HealthModule,
    AuthModule,
    MeterPointsModule,
    ImportModule,
    AggregationModule,
    TradingReadModule,
  ],
})
export class AppModule {}
