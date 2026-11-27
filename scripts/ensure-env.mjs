// Creates apps/api/.env from .env.example on a fresh clone, so `pnpm dev` can start.
// Never overwrites an existing .env. Usage: node scripts/ensure-env.mjs [app directory]
import { constants, copyFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const dir = process.argv[2] ?? 'apps/api';
const env = join(dir, '.env');

if (!existsSync(env)) {
  copyFileSync(join(dir, '.env.example'), env, constants.COPYFILE_EXCL);
  console.log(`Created ${env} from .env.example with the local defaults.`);
  console.log(
    'OctoMesh credentials are still empty: add OCTO_CLIENT_ID and OCTO_CLIENT_SECRET there before running import jobs.',
  );
}
