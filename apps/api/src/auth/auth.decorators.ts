import { SetMetadata } from '@nestjs/common';
import type { Role } from './auth-user.js';

export const IS_PUBLIC = 'auth:isPublic';
export const REQUIRED_ROLES = 'auth:roles';

/** Route needs no login (health checks). Everything else is protected by default. */
export const Public = () => SetMetadata(IS_PUBLIC, true);

/** Caller needs at least one of these roles. */
export const Roles = (...roles: Role[]) => SetMetadata(REQUIRED_ROLES, roles);
