import 'reflect-metadata';
import { Logger as NestLogger } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { Logger } from 'nestjs-pino';
import { JobRegistry } from './jobs/job-registry.js';
import { JobsModule } from './jobs/jobs.module.js';

// Entry point for Kubernetes CronJobs: node dist/job.js <job-name> [YYYY-MM-DD]
const [name, ...args] = process.argv.slice(2);

const app = await NestFactory.createApplicationContext(JobsModule, { bufferLogs: true });
app.useLogger(app.get(Logger));
const logger = new NestLogger('Job');
const started = performance.now();

try {
  logger.log({ job: name, args }, 'job started');
  await app.get(JobRegistry).run(name, args);
  logger.log({ job: name, durationMs: Math.round(performance.now() - started) }, 'job finished');
} catch (error) {
  logger.error({ job: name, err: error }, 'job failed');
  process.exitCode = 1;
} finally {
  await app.close();
}
