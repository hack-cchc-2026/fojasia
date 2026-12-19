import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, execFile } from 'node:child_process';
import { createServer } from 'node:http';
import { createServer as netServer } from 'node:net';
import { mkdtempSync, writeFileSync, readFileSync, rmSync, chmodSync, statSync, renameSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { randomUUID, createHash } from 'node:crypto';
import { Wallet, encryptKeystoreJson, toQuantity } from 'ethers';
import { abi, referenceId, registerData, writeJson, jsonFile, artifact, fingerprint } from '../src/common.mjs';
import { Rpc } from '../src/rpc.mjs';

const root = mkdtempSync(join(tmpdir(), 'fojasia-gateway-'));
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let anvil, url, wallet, secrets, secretEnv;

async function freePort() {
  const server = netServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}
async function rpc(method, params = [], endpoint = url) {
  const r = await fetch(endpoint, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ id: 1, jsonrpc: '2.0', method, params }) });
  const v = await r.json();
  assert.ok(!v.error, `Local RPC rejected ${method}`);
  return v.result;
}
function cli(args, env = secretEnv) {
  return new Promise(resolve => execFile(process.execPath, ['src/cli.mjs', ...args], {
    env: { ...process.env, FOJASIA_KEYSTORE: '', FOJASIA_PASSWORD_FILE: '', FOJASIA_FUJI_RPC_URL: '', ...env },
    timeout: 20000, maxBuffer: 1024 * 1024,
  }, (error, stdout, stderr) => {
    // Do not include full command/exception objects in assertions (may contain env).
    let json;
    try { json = JSON.parse(stdout || stderr); }
    catch { json = { status: 'invalid_cli_output' }; }
    resolve({ exit: error?.code ?? 0, json, stdout, stderr });
  }));
}
function setup(endpoint = url, overrides = {}) {
  const dir = mkdtempSync(join(root, 'case-'));
  const catalog = { activeProfile: 'fuji-c-chain', profiles: {
    'fuji-c-chain': { chainId: 43113, rpcUrl: endpoint, rpcTimeoutMs: 1000, confirmationTimeoutMs: 1500, maxTransactionFeeAvax: '0.01', ...overrides },
  } };
  const catalogPath = join(dir, 'profiles.json');
  writeJson(catalogPath, catalog);
  const state = join(dir, 'gateway.sqlite');
  const deployment = join(dir, 'deployment.json');
  const evidence = join(dir, 'evidence.json');
  const request = jsonFile('fixtures/synthetic-v1.json');
  request.idempotencyKey = randomUUID();
  request.evidence.reference = 'ev-' + randomUUID().replaceAll('-', '');
  const requestPath = join(dir, 'request.json');
  writeJson(requestPath, request);
  return { dir, catalog, catalogPath, state, deployment, evidence, request, requestPath,
    args: ['--profiles', catalogPath, '--state', state] };
}
async function deploy(ctx) {
  const result = await cli(['deploy', ...ctx.args, '--out', ctx.deployment]);
  assert.equal(result.exit, 0, result.json.code ?? result.json.reason);
  assert.equal(result.json.state, 'confirmed');
  assert.equal(result.json.destination.chainId, 43113);
  return result.json;
}
async function register(ctx, more = [], env) {
  return cli(['register', ...ctx.args, '--deployment', ctx.deployment, '--request', ctx.requestPath, '--out', ctx.evidence, ...more], env);
}
async function proxy(transform) {
  const counts = {};
  const server = createServer(async (req, res) => {
    let text = '';
    for await (const chunk of req) text += chunk;
    const input = JSON.parse(text);
    counts[input.method] = (counts[input.method] ?? 0) + 1;
    const upstream = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: text });
    let output = await upstream.json();
    const action = await transform(input, output);
    if (action?.delay) await sleep(action.delay);
    output = action?.output ?? output;
    if (!res.destroyed) { res.setHeader('content-type', 'application/json'); res.end(JSON.stringify(output)); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  return { url: `http://127.0.0.1:${server.address().port}`, counts,
    close: async () => { server.closeAllConnections(); await new Promise(resolve => server.close(resolve)); } };
}

before(async () => {
  const port = await freePort();
  url = `http://127.0.0.1:${port}`;
  // No public fork and no Anvil account/key output.
  anvil = spawn(process.execPath, ['node_modules/@foundry-rs/anvil/bin.mjs', '--silent', '--host', '127.0.0.1', '--port', String(port), '--chain-id', '43113'], { stdio: 'ignore' });
  let ready = false;
  for (let i = 0; i < 80; i++) {
    try { ready = (await rpc('eth_chainId')) === '0xa869'; if (ready) break; } catch { /* startup */ }
    if (anvil.exitCode !== null) break;
    await sleep(100);
  }
  assert.ok(ready, 'Local Anvil could not start; check its platform dependencies');
  wallet = Wallet.createRandom();
  secrets = { privateKey: wallet.privateKey, password: randomUUID() };
  const keyFile = join(root, 'signer.json'), passwordFile = join(root, 'password');
  writeFileSync(keyFile, await encryptKeystoreJson({ address: wallet.address, privateKey: wallet.privateKey }, secrets.password,
    { scrypt: { N: 1024, r: 8, p: 1 } }), { mode: 0o600 });
  writeFileSync(passwordFile, secrets.password, { mode: 0o600 });
  secretEnv = { FOJASIA_KEYSTORE: keyFile, FOJASIA_PASSWORD_FILE: passwordFile };
  await rpc('anvil_setBalance', [wallet.address, toQuantity(10n ** 20n)]);
});
after(() => { anvil?.kill('SIGTERM'); rmSync(root, { recursive: true, force: true }); });

test('versioned artifact builds reproducibly and fixture hash matches synthetic bytes', async () => {
  const beforeHash = fingerprint(artifact);
  await new Promise((resolve, reject) => execFile(process.execPath, ['scripts/build.mjs'], (error) => error ? reject(new Error('Build failed')) : resolve()));
  assert.equal(fingerprint(jsonFile('artifacts/DocumentRegistry.json')), beforeHash);
  assert.equal(jsonFile('fixtures/synthetic-v1.json').evidence.sha256, createHash('sha256').update(readFileSync('fixtures/synthetic-v1.txt')).digest('hex'));
});

test('check uses no signer and confirms RPC chain ID before any secret access', async () => {
  const ctx = setup();
  const result = await cli(['check', ...ctx.args], {});
  assert.equal(result.exit, 0);
  assert.equal(result.json.chainId, 43113);
  assert.equal(statSync(ctx.dir).mode & 0o077, 0);
});

test('deploy, register and independent verification work across separate CLI processes', async () => {
  const ctx = setup();
  await deploy(ctx);
  const result = await register(ctx);
  assert.equal(result.exit, 0, result.json.reason);
  assert.equal(result.json.state, 'confirmed');
  assert.match(result.json.txHash, /^0x[0-9a-f]{64}$/);
  assert.equal(statSync(ctx.state).mode & 0o077, 0);
  // Verification must not consult a state DB, deployment, key, password or active profile.
  renameSync(ctx.state, ctx.state + '.saved');
  ctx.catalog.activeProfile = 'optional-l1';
  ctx.catalog.profiles['optional-l1'] = { chainId: 99999, rpcUrl: 'http://127.0.0.1:1' };
  writeJson(ctx.catalogPath, ctx.catalog);
  const verified = await cli(['verify', '--profiles', ctx.catalogPath, '--evidence', ctx.evidence], {});
  assert.equal(verified.exit, 0, verified.json.code);
  assert.equal(verified.json.status, 'match');
  assert.equal(verified.json.txHash, result.json.txHash);
  const altered = await cli(['verify', '--profiles', ctx.catalogPath, '--evidence', ctx.evidence, '--sha256', 'd'.repeat(64)], {});
  assert.equal(altered.exit, 3);
  assert.equal(altered.json.status, 'mismatch');
});

test('real HTTP timeout after upstream acceptance reconciles once, signerless, after restart and active-profile change', async () => {
  let drop = false;
  // The shared runner CPU quota must not turn ordinary RPC calls into the injected fault.
  // Keep the submission delay strictly above the RPC deadline; all safety assertions remain.
  const transport = await proxy((input) => input.method === 'eth_sendRawTransaction' && drop ? { delay: 5000 } : undefined);
  try {
    const ctx = setup(transport.url, { rpcTimeoutMs: 2000 });
    const deployment = await deploy(ctx);
    drop = true;
    const timedOut = await register(ctx);
    assert.equal(timedOut.exit, 2);
    assert.equal(timedOut.json.state, 'uncertain');
    assert.equal(timedOut.json.reason, 'RPC_TIMEOUT');
    assert.match(timedOut.json.txHash, /^0x[0-9a-f]{64}$/);
    const submissions = transport.counts.eth_sendRawTransaction;
    renameSync(ctx.deployment, ctx.deployment + '.saved');
    ctx.catalog.activeProfile = 'optional-l1';
    ctx.catalog.profiles['optional-l1'] = { chainId: 99999, rpcUrl: 'http://127.0.0.1:1' };
    writeJson(ctx.catalogPath, ctx.catalog);
    const retried = await register(ctx, [], {});
    assert.equal(retried.exit, 0, retried.json.reason);
    assert.equal(retried.json.txHash, timedOut.json.txHash);
    assert.equal(retried.json.destination.contractAddress, deployment.destination.contractAddress);
    assert.equal(transport.counts.eth_sendRawTransaction, submissions);
    assert.ok(transport.counts.eth_getTransactionReceipt > 0);
    const count = await rpc('eth_call', [{ to: deployment.destination.contractAddress, data: abi.encodeFunctionData('registrationCount') }, 'latest']);
    assert.equal(abi.decodeFunctionResult('registrationCount', count)[0], 1n);
    const verified = await cli(['verify', '--profiles', ctx.catalogPath, '--evidence', ctx.evidence], {});
    assert.equal(verified.json.status, 'match', verified.json.reason);
  } finally { await transport.close(); }
});

test('documented response-loss switch leaves an uncertain receipt then reconciles without another submission', async () => {
  const ctx = setup();
  const deployed = await deploy(ctx);
  const first = await register(ctx, ['--simulate-timeout-after-submit']);
  assert.equal(first.exit, 2);
  assert.equal(first.json.reason, 'SIMULATED_POST_SUBMIT_TIMEOUT');
  const nonce = await rpc('eth_getTransactionCount', [wallet.address, 'latest']);
  const retry = await register(ctx, [], {});
  assert.equal(retry.json.state, 'confirmed');
  assert.equal(retry.json.txHash, first.json.txHash);
  assert.equal(await rpc('eth_getTransactionCount', [wallet.address, 'latest']), nonce);
  assert.equal(retry.json.destination.contractAddress, deployed.destination.contractAddress);
});

test('wrong-chain RPC is rejected before signer files or eth_sendRawTransaction', async () => {
  const transport = await proxy((input, output) => input.method === 'eth_chainId' ? { output: { ...output, result: '0xa86a' } } : undefined);
  try {
    const ctx = setup(transport.url);
    const result = await cli(['deploy', ...ctx.args, '--out', ctx.deployment], { FOJASIA_KEYSTORE: '/missing/key', FOJASIA_PASSWORD_FILE: '/missing/password' });
    assert.equal(result.json.code, 'WRONG_CHAIN');
    assert.equal(transport.counts.eth_sendRawTransaction ?? 0, 0);
  } finally { await transport.close(); }
});

test('configured mainnet or optional L1 cannot be used for new writes', async () => {
  for (const chainId of [43114, 99999]) {
    const ctx = setup(url, { chainId });
    const result = await cli(['deploy', ...ctx.args, '--out', ctx.deployment], {});
    assert.equal(result.json.code, 'FUJI_ONLY');
  }
});

test('same idempotency key with changed hash is rejected without signing or submission', async () => {
  const ctx = setup();
  await deploy(ctx);
  const first = await register(ctx);
  assert.equal(first.exit, 0);
  const nonce = await rpc('eth_getTransactionCount', [wallet.address, 'latest']);
  ctx.request.evidence.sha256 = 'c'.repeat(64);
  writeJson(ctx.requestPath, ctx.request);
  const conflict = await register(ctx, [], {});
  assert.equal(conflict.json.code, 'IDEMPOTENCY_CONFLICT');
  assert.equal(await rpc('eth_getTransactionCount', [wallet.address, 'latest']), nonce);
});

test('contract restricts writer, is immutable per reference/version, and duplicate registration is a no-op', async () => {
  const ctx = setup();
  const deployed = await deploy(ctx);
  assert.equal((await register(ctx)).exit, 0);
  const rpcClient = new Rpc({ url, timeoutMs: 1000 });
  const contract = deployed.destination.contractAddress;
  await assert.rejects(rpcClient.call('eth_call', [{ from: Wallet.createRandom().address, to: contract, data: registerData(ctx.request.evidence) }, 'latest']), { code: 'RPC_REJECTED' });
  const duplicate = await rpc('eth_call', [{ from: wallet.address, to: contract, data: registerData(ctx.request.evidence) }, 'latest']);
  assert.equal(abi.decodeFunctionResult('register', duplicate)[0], false);
  await assert.rejects(rpcClient.call('eth_call', [{ from: wallet.address, to: contract, data: registerData({ ...ctx.request.evidence, sha256: 'c'.repeat(64) }) }, 'latest']), { code: 'RPC_REJECTED' });
  for (const args of [['0x' + '0'.repeat(64), 1, '0x' + 'a'.repeat(64)], [referenceId(ctx.request.evidence), 0, '0x' + 'a'.repeat(64)]]) {
    await assert.rejects(rpcClient.call('eth_call', [{ from: wallet.address, to: contract, data: abi.encodeFunctionData('register', args) }, 'latest']), { code: 'RPC_REJECTED' });
  }
});

test('sensitive fields and non-synthetic evidence are rejected before signing', async () => {
  for (const change of [{ synthetic: false }, { pdf: 'synthetic but forbidden field' }]) {
    const ctx = setup();
    Object.assign(ctx.request.evidence, change);
    writeJson(ctx.requestPath, ctx.request);
    const result = await cli(['register', ...ctx.args, '--request', ctx.requestPath, '--out', ctx.evidence], {});
    assert.equal(result.exit, 1);
  }
});

test('verification rejects altered receipt, event hash, destination and RPC origin', async () => {
  const ctx = setup();
  await deploy(ctx);
  const registered = (await register(ctx)).json;
  for (const mutate of [
    e => { e.receipt.eventIndex++; },
    e => { e.evidence.sha256 = 'c'.repeat(64); },
    e => { e.destination.contractAddress = Wallet.createRandom().address; },
    e => { e.destination.chainId = 99999; },
    e => { e.receipt.blockHash = '0x' + 'a'.repeat(64); },
  ]) {
    const altered = structuredClone(registered); mutate(altered); writeJson(ctx.evidence, altered);
    const result = await cli(['verify', '--profiles', ctx.catalogPath, '--evidence', ctx.evidence], {});
    assert.equal(result.exit, 1);
    assert.notEqual(result.json.status, 'match');
  }
});

test('cached confirmations become uncertain when receipt disappears; retry never signs again', async () => {
  let hide = false;
  const transport = await proxy((input, output) => hide && input.method === 'eth_getTransactionReceipt' ? { output: { ...output, result: null } } : undefined);
  try {
    const ctx = setup(transport.url, { confirmationTimeoutMs: 50 });
    await deploy(ctx);
    const registered = await register(ctx);
    assert.equal(registered.exit, 0);
    hide = true;
    const sends = transport.counts.eth_sendRawTransaction;
    const retried = await register(ctx, [], {});
    assert.equal(retried.exit, 2);
    assert.equal(retried.json.state, 'uncertain');
    assert.equal(retried.json.receipt, undefined);
    assert.equal(transport.counts.eth_sendRawTransaction, sends);
  } finally { await transport.close(); }
});

test('unavailable original RPC produces not-verifiable, never mismatch or a fallback write', async () => {
  const ctx = setup();
  await deploy(ctx);
  assert.equal((await register(ctx)).exit, 0);
  ctx.catalog.profiles['fuji-c-chain'].rpcUrl = 'http://127.0.0.1:1';
  writeJson(ctx.catalogPath, ctx.catalog);
  const result = await cli(['verify', '--profiles', ctx.catalogPath, '--evidence', ctx.evidence], {});
  assert.equal(result.exit, 2);
  assert.equal(result.json.status, 'not_verifiable');
  assert.equal(result.json.reason, 'RPC_UNAVAILABLE');
});

test('unfunded or unauthorized signer cannot submit; errors never contain secrets', async () => {
  const ctx = setup();
  const deployed = await deploy(ctx);
  const second = Wallet.createRandom();
  const secondKey = join(ctx.dir, 'second.json');
  writeFileSync(secondKey, await encryptKeystoreJson({ address: second.address, privateKey: second.privateKey }, secrets.password, { scrypt: { N: 1024, r: 8, p: 1 } }), { mode: 0o600 });
  const env = { ...secretEnv, FOJASIA_KEYSTORE: secondKey };
  const unauthorized = await register(ctx, [], env);
  assert.equal(unauthorized.json.code, 'UNAUTHORIZED_SIGNER');
  const unfunded = setup();
  const result = await cli(['deploy', ...unfunded.args, '--out', unfunded.deployment], env);
  assert.equal(result.json.code, 'INSUFFICIENT_TEST_AVAX');
  chmodSync(secondKey, 0o644);
  const insecure = await cli(['deploy', ...unfunded.args, '--out', unfunded.deployment], env);
  assert.equal(insecure.json.code, 'INSECURE_SECRET_FILE');
  for (const output of [unauthorized, result, insecure]) {
    for (const secret of [secrets.privateKey, second.privateKey, secrets.password]) assert.ok(!(output.stdout + output.stderr).includes(secret), 'Secret must never appear in CLI output');
  }
  const checked = await cli(['check', ...ctx.args, '--deployment', ctx.deployment, '--signer', wallet.address], {});
  assert.equal(checked.json.authorizedRegistrar, true);
  assert.equal(checked.json.contractAddress, deployed.destination.contractAddress);
});
