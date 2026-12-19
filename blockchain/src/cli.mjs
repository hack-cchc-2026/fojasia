import { parseArgs } from 'node:util';
import { Store } from './store.mjs';
import { GatewayError, ensure, jsonFile, writeJson } from './common.mjs';
import { check, writeOperation, verify } from './gateway.mjs';

async function main() {
  const { values: args, positionals } = parseArgs({
    allowPositionals: true, strict: true,
    options: {
      profiles: { type: 'string', default: 'config/profiles.json' },
      state: { type: 'string', default: '.fojasia/gateway.sqlite' },
      deployment: { type: 'string' }, request: { type: 'string' }, evidence: { type: 'string' },
      out: { type: 'string' }, signer: { type: 'string' }, sha256: { type: 'string' },
      'simulate-timeout-after-submit': { type: 'boolean', default: false },
    },
  });
  ensure(positionals.length === 1 && ['check', 'deploy', 'register', 'verify'].includes(positionals[0]), 'USAGE: check|deploy|register|verify');
  const command = positionals[0];
  const catalog = jsonFile(args.profiles);
  let result;
  if (command === 'check') result = await check(catalog, { deployment: args.deployment && jsonFile(args.deployment), signer: args.signer });
  else if (command === 'verify') {
    ensure(args.evidence, 'EVIDENCE_FILE_REQUIRED');
    result = await verify(catalog, jsonFile(args.evidence), args.sha256);
  } else {
    ensure(args.out, 'OUTPUT_FILE_REQUIRED');
    ensure(command !== 'register' || args.request, 'REQUEST_FILE_REQUIRED');
    const store = new Store(args.state);
    try {
      // Existing requests reconcile without loading a signer or deployment file.
      const request = command === 'register' ? jsonFile(args.request) : undefined;
      const deployment = command === 'register' && args.deployment ? () => jsonFile(args.deployment) : undefined;
      result = await writeOperation({ store, catalog, request, deployment, simulateTimeout: args['simulate-timeout-after-submit'] });
    } finally { store.close(); }
  }
  if (args.out) writeJson(args.out, result);
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.status === 'not_verifiable' || (result.state && result.state !== 'confirmed') ? 2
    : result.status === 'mismatch' ? 3 : 0;
}

main().catch(error => {
  // Intentionally no stack/message/cause from libraries, filesystem, keystore or RPC.
  console.error(JSON.stringify({ status: 'error', code: error instanceof GatewayError ? error.code : 'OPERATION_FAILED' }));
  process.exitCode = 1;
});
