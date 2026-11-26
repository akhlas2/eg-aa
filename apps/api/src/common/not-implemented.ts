import { NotImplementedException } from '@nestjs/common';

/** Placeholder for skeleton parts; names the work step that implements them. */
export function notImplementedYet(feature: string, step: string): never {
  throw new NotImplementedException(`${feature} is not implemented yet (${step})`);
}
