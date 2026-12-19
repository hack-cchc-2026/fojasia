/**
 * Preflight, despliegue controlado, conciliación y reenvío separado.
 * Conserva deploy-flow.mjs como ensayo exclusivo de Anvil.
 * GATE: PREPARE_ONLY. Fuji exige archivo local de autorización CTO.
 */
import { parseArgs } from 'node:util';
import { mkdirSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { GatewayError, ensure, jsonFile } from '../src/common.mjs';
import {
  deployInstitutional, loadPublicConfig, preflight, rebroadcastInstitutional, resumeInstitutional,
} from '../src/fuji-institutional.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(ROOT);

function writePublic(path, value) {
  mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
  const temporary = `${path}.${randomUUID()}.tmp`;
  writeFileSync(temporary, JSON.stringify(value, null, 2) + '\n', { mode: 0o600 });
  renameSync(temporary, path);
}

async function main() {
  const { values: args, positionals } = parseArgs({
    allowPositionals: true, strict: true,
    options: {
      config: { type: 'string', default: 'config/fuji-institutional.json' },
      profiles: { type: 'string', default: 'config/profiles.json' },
      out: { type: 'string' },
      'allow-anvil': { type: 'boolean', default: false },
      'authorize-rebroadcast': { type: 'boolean', default: false },
    },
  });
  ensure(positionals.length === 1 && ['preflight', 'deploy', 'resume', 'rebroadcast'].includes(positionals[0]), 'USAGE: preflight|deploy|resume|rebroadcast');
  const command = positionals[0];
  const catalog = jsonFile(args.profiles);
  const publicConfig = loadPublicConfig(args.config);
  const options = { catalog, publicConfig, allowAnvil: args['allow-anvil'] };
  let result;
  if (command === 'preflight') result = await preflight(options);
  else if (command === 'deploy') result = await deployInstitutional(options);
  else if (command === 'resume') result = await resumeInstitutional(options);
  else result = await rebroadcastInstitutional({ ...options, authorizeRebroadcast: args['authorize-rebroadcast'] });
  const out = args.out ?? (command === 'preflight'
    ? '.fojasia/fuji-institutional/preflight.json'
    : `.fojasia/fuji-institutional/${command}.json`);
  writePublic(out, result);
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.status === 'ok' || result.status === 'prepare_only' ? 0 : 2;
}

main().catch(error => {
  console.error(JSON.stringify({ status: 'error', code: error instanceof GatewayError ? error.code : 'FUJI_DEPLOY_FAILED' }));
  process.exitCode = 1;
});
