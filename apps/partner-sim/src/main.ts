// Partner simulator: AIT forecast stand-in and three IMC trading platforms on localhost (D22).
// Usage: pnpm sim   (SIM_ROLES=ait,A,B,C by default; SIM_C_MODE sets platform C's fault mode)
import { createAitStandIn, loadFixture } from './ait.ts';
import {
  adminToken,
  aitKey,
  aitPort,
  community,
  fixturePath,
  host,
  imcKey,
  platforms,
} from './config.ts';
import { listen } from './http.ts';
import { createPlatform, FAULT_MODES, type FaultMode } from './imc.ts';

const roles = new Set((process.env.SIM_ROLES ?? 'ait,A,B,C').split(',').map((r) => r.trim()));
const cMode = (process.env.SIM_C_MODE ?? 'flaky') as FaultMode;
if (!FAULT_MODES.includes(cMode))
  throw new Error(`SIM_C_MODE must be one of ${FAULT_MODES.join(', ')}`);

const lines: string[] = [];

if (roles.has('ait')) {
  const fixture = loadFixture(fixturePath);
  const ait = createAitStandIn({ apiKey: aitKey, communityId: community, adminToken, fixture });
  const port = await listen(ait.server, aitPort, host);
  lines.push(
    `AIT stand-in  http://${host}:${port}  (${fixture.size > 0 ? `${fixture.size} days from ${fixturePath}` : 'seasonal model, no fixture'})`,
  );
}

for (const config of platforms) {
  if (!roles.has(config.name)) continue;
  const mode = config.name === 'C' ? cMode : 'none';
  const platform = createPlatform({
    ...config,
    adminToken,
    mode,
    community: { code: community, apiKey: imcKey },
  });
  const port = await listen(platform.server, config.port, host);
  lines.push(
    `Platform ${config.name}    http://${host}:${port}  (rule ${config.rule}, mode ${mode})`,
  );
}

console.log(
  ['Partner simulator running (local test keys, see apps/partner-sim/README.md):', ...lines].join(
    '\n  ',
  ),
);
