export enum Role {
  Admin = 'admin',
  Member = 'member',
}

/** The authenticated caller. Members only see their own metering points. */
export interface AuthUser {
  id: string;
  roles: Role[];
  meterPointIds?: string[];
}

declare global {
  // eslint-disable-next-line @typescript-eslint/no-namespace -- standard Express request augmentation
  namespace Express {
    interface Request {
      user?: AuthUser;
    }
  }
}
