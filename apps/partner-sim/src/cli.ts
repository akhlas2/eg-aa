// Controls a running partner simulator.
//   pnpm sim:ctl open <YYYY-MM-DD> [scenario] [--platform A|B|C|all] [--minutes N]
//   pnpm sim:ctl close <YYYY-MM-DD> [--platform A|B|C|all]
//   pnpm sim:ctl mode <A|B|C> <none|flaky|lost-answer|down|slow|reject|reserve-outage>
//   pnpm sim:ctl ait-mode <ok|down|slow|fail|absurd>
//   pnpm sim:ctl state [--platform A|B|C]
import { parseArgs } from 'node:util';
import { adminToken, aitPort, host, platforms } from './config.ts';

const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: {
    platform: { type: 'string', default: 'all' },
    minutes: { type: 'string', default: '60' },
  },
});
const [command, ...args] = positionals;

const targets =
  values.platform === 'all' ? platforms : platforms.filter((p) => p.name === values.platform);
if (targets.length === 0) throw new Error(`unknown platform ${values.platform}`);

async function call(port: number, method: string, path: string, body?: unknown) {
  const response = await fetch(`http://${host}:${port}${path}`, {
    method,
    headers: { Authorization: `Bearer ${adminToken}`, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  return { status: response.status, body: text ? (JSON.parse(text) as unknown) : null };
}

const print = (label: string, result: { status: number; body: unknown }) =>
  console.log(`${label}: ${result.status} ${JSON.stringify(result.body, null, 2)}`);

switch (command) {
  case 'open': {
    const [deliveryDate, scenario = 'balanced'] = args;
    for (const p of targets) {
      print(
        `platform ${p.name}`,
        await call(p.port, 'POST', '/sim/markets', {
          deliveryDate,
          scenario,
          minutesOpen: Number(values.minutes),
        }),
      );
    }
    break;
  }
  case 'close': {
    for (const p of targets)
      print(`platform ${p.name}`, await call(p.port, 'POST', `/markets/${args[0]}/close`));
    break;
  }
  case 'mode': {
    const [name, mode] = args;
    const p = platforms.find((x) => x.name === name);
    if (!p) throw new Error(`unknown platform ${name}`);
    print(`platform ${p.name}`, await call(p.port, 'POST', '/sim/mode', { mode }));
    break;
  }
  case 'ait-mode':
    print('ait', await call(aitPort, 'POST', '/sim/mode', { mode: args[0] }));
    break;
  case 'state':
    for (const p of targets) print(`platform ${p.name}`, await call(p.port, 'GET', '/sim/state'));
    break;
  default:
    console.log(
      'commands: open, close, mode, ait-mode, state (see the comment at the top of src/cli.ts)',
    );
    process.exitCode = 1;
}
