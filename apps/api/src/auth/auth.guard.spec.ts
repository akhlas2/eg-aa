import { ForbiddenException, UnauthorizedException, type ExecutionContext } from '@nestjs/common';
import type { ConfigService } from '@nestjs/config';
import { Reflector } from '@nestjs/core';
import { describe, expect, it, vi } from 'vitest';
import type { AuditService } from '../audit/audit.service.js';
import type { Env } from '../config/env.js';
import { Public, Roles } from './auth.decorators.js';
import { AuthGuard } from './auth.guard.js';
import { Role } from './auth-user.js';

class TestController {
  @Public()
  open(): void {}

  plain(): void {}

  @Roles(Role.Member)
  membersOnly(): void {}
}

function setup(authMode: Env['AUTH_MODE']) {
  const config = { get: () => authMode } as unknown as ConfigService<Env, true>;
  const audit = { record: vi.fn() };
  const guard = new AuthGuard(new Reflector(), config, audit as unknown as AuditService);
  return { guard, audit };
}

function contextFor(handler: () => void, request: Record<string, unknown> = {}) {
  const req = { method: 'GET', path: '/api/v1/test', id: 'req-1', ...request };
  const context = {
    getHandler: () => handler,
    getClass: () => TestController,
    switchToHttp: () => ({ getRequest: () => req }),
  } as unknown as ExecutionContext;
  return { context, req };
}

describe('AuthGuard', () => {
  it('lets public routes through without login', async () => {
    const { guard } = setup('oidc');
    const { context } = contextFor(TestController.prototype.open);
    await expect(guard.canActivate(context)).resolves.toBe(true);
  });

  it('fails closed in oidc mode until login is implemented', async () => {
    const { guard } = setup('oidc');
    const { context } = contextFor(TestController.prototype.plain);
    await expect(guard.canActivate(context)).rejects.toBeInstanceOf(UnauthorizedException);
  });

  it('attaches the dev user in dev mode', async () => {
    const { guard } = setup('dev');
    const { context, req } = contextFor(TestController.prototype.plain);
    await expect(guard.canActivate(context)).resolves.toBe(true);
    expect(req).toMatchObject({ user: { id: 'dev-admin', roles: [Role.Admin] } });
  });

  it('rejects a missing role and records it in the audit log', async () => {
    const { guard, audit } = setup('dev');
    const { context } = contextFor(TestController.prototype.membersOnly);
    await expect(guard.canActivate(context)).rejects.toBeInstanceOf(ForbiddenException);
    expect(audit.record).toHaveBeenCalledWith(
      expect.objectContaining({
        action: 'ACCESS',
        outcome: 'DENIED',
        actor: 'dev-admin',
        requestId: 'req-1',
      }),
    );
  });
});
