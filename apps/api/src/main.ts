import 'reflect-metadata';
import { VersioningType } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { NestFactory } from '@nestjs/core';
import { DocumentBuilder, SwaggerModule } from '@nestjs/swagger';
import { Logger } from 'nestjs-pino';
import { AppModule } from './app.module.js';
import type { Env } from './config/env.js';

const app = await NestFactory.create(AppModule, { bufferLogs: true });
app.useLogger(app.get(Logger));

// API under /api/v1/...; Kubernetes probes stay at /health and /ready.
app.setGlobalPrefix('api', { exclude: ['health', 'ready'] });
app.enableVersioning({ type: VersioningType.URI, defaultVersion: '1' });

// On SIGTERM (pod shutdown) Nest stops accepting requests and closes connections cleanly.
app.enableShutdownHooks();

const config = app.get<ConfigService<Env, true>>(ConfigService);
if (config.get('SWAGGER_ENABLED', { infer: true })) {
  const documentConfig = new DocumentBuilder()
    .setTitle('eg-aa API')
    .setDescription('REST API of the energy community eg-aa')
    .setVersion('1')
    .build();
  SwaggerModule.setup('api/docs', app, () => SwaggerModule.createDocument(app, documentConfig));
}

await app.listen(config.get('PORT', { infer: true }), '0.0.0.0');
