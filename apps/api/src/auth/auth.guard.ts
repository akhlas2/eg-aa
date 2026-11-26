import {
  ForbiddenException,
  Injectable,
  Logger,
  UnauthorizedException,
  type CanActivate,
  type ExecutionContext,
} from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { Reflector } from '@nestjs/core';
import type { Request } from 'express';
import { AuditService } from '../audit/audit.service.js';
import type { Env } from '../config/env.js';
import { IS_PUBLIC, REQUIRED_ROLES } from './auth.decorators.js';
import { Role, type AuthUser } from './auth-user.js';

const DEV_USER: AuthUser = { id: 'dev-admin', roles: [Role.Admin] };

/**
 * Global guard: every route requires a logged-in user unless marked @Public().
 * - AUTH_MODE=dev: every request is a fixed admin (local development only).
 * - AUTH_MODE=oidc: login via OctoMesh (to be implemented); until then it fails closed.
 * Authentication failures go to the technical log, authorization denials also to the audit log.
 */
@Injectable()
export class AuthGuard implements CanActivate {
  private readonly logger = new Logger(AuthGuard.name);

  constructor(
    private readonly reflector: Reflector,
    private readonly config: ConfigService<Env, true>,
    private readonly audit: AuditService,
  ) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const targets = [context.getHandler(), context.getClass()];
    if (this.reflector.getAllAndOverride<boolean>(IS_PUBLIC, targets)) {
      return true;
    }

    const request = context.switchToHttp().getRequest<Request & { id?: string }>();
    const user = this.authenticate(request);
    if (!user) {
      this.logger.warn({ path: request.path, requestId: request.id }, 'unauthenticated request');
      throw new UnauthorizedException();
    }
    request.user = user;

    const required = this.reflector.getAllAndOverride<Role[] | undefined>(REQUIRED_ROLES, targets);
    if (required && !required.some((role) => user.roles.includes(role))) {
      await this.audit.record({
        action: 'ACCESS',
        outcome: 'DENIED',
        actor: user.id,
        target: `${request.method} ${request.path}`,
        requestId: request.id,
        details: { requiredRoles: required, userRoles: user.roles },
      });
      throw new ForbiddenException();
    }
    return true;
  }

  private authenticate(_request: Request): AuthUser | undefined {
    if (this.config.get('AUTH_MODE', { infer: true }) === 'dev') {
      return DEV_USER;
    }
    // TODO(auth): validate the session cookie / OctoMesh token (OpenID Connect).
    return undefined;
  }
}
