import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { Wallet, encryptKeystoreJson } from 'ethers';
import { jsonFile } from '../src/common.mjs';
import {
  AUTHORIZATION_ENV, AUTHORIZATION_VALUE, canonicalPlanHash, deployInstitutional, preflight,
  resumeInstitutional, validatePublicPlan,
} from '../src/fuji-institutional.mjs';

const root = mkdtempSync(join(tmpdir(), 'fojasia-fuji-'));
chmodSync(root, 0o700);
let anvil, rpcUrl, catalog, publicConfig, env, secrets;

async function freePort() {
  const server = createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function rpc(method, params = []) {
  const response = await fetch(rpcUrl, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
  });
  return (await response.json()).result;
}

async function writeKeystore(wallet, password, name) {
  const path = join(root, name);
  writeFileSync(path, await encryptKeystoreJson(
    { address: wallet.address, privateKey: wallet.privateKey }, password,
    { scrypt: { N: 1024, r: 8, p: 1 } },
  ), { mode: 0o600 });
  return path;
}

function anvilCatalog(url = rpcUrl, overrides = {}) {
  return {
    activeProfile: 'fuji-c-chain',
    profiles: {
      'fuji-c-chain': { chainId: 43113, rpcUrl: 'https://api.avax-test.network/ext/bc/C/rpc' },
      'fuji-fojasia-institutional': {
        chainId: 43113, rpcUrl: url, rpcTimeoutMs: 2000, confirmationTimeoutMs: 4000,
        maxTransactionFeeAvax: '0.01', journal: join(root, `journal-${Math.random().toString(16).slice(2)}.sqlite`),
        ...overrides,
      },
    },
  };
}

before(async () => {
  const port = await freePort();
  rpcUrl = `http://127.0.0.1:${port}`;
  anvil = spawn(process.execPath, [
    'node_modules/@foundry-rs/anvil/bin.mjs', '--silent', '--host', '127.0.0.1',
    '--port', String(port), '--chain-id', '43113',
  ], { stdio: 'ignore' });
  let ready = false;
  for (let attempt = 0; attempt < 80; attempt++) {
    try { ready = (await rpc('eth_chainId')) === '0xa869'; if (ready) break; } catch { /* startup */ }
    if (anvil.exitCode !== null) break;
    await delay(100);
  }
  assert.equal(ready, true);

  const owner = Wallet.createRandom();
  const registrar = Wallet.createRandom();
  const roles = {
    requester: Wallet.createRandom().address, source: Wallet.createRandom().address,
    receiver: Wallet.createRandom().address, reviewer: Wallet.createRandom().address,
    verifier: Wallet.createRandom().address,
  };
  secrets = { ownerPassword: 'owner-local-test', registrarPassword: 'registrar-local-test', owner, registrar };
  const ownerKey = await writeKeystore(owner, secrets.ownerPassword, 'owner.json');
  const registrarKey = await writeKeystore(registrar, secrets.registrarPassword, 'registrar.json');
  const passwordFile = join(root, 'registrar.password');
  writeFileSync(passwordFile, secrets.registrarPassword, { mode: 0o600 });
  env = {
    FOJASIA_OWNER_KEYSTORE: ownerKey,
    FOJASIA_KEYSTORE: registrarKey,
    FOJASIA_PASSWORD_FILE: passwordFile,
  };
  await rpc('anvil_setBalance', [owner.address, '0x56bc75e2d63100000']);
  await rpc('anvil_setBalance', [registrar.address, '0x56bc75e2d63100000']);

  const baseline = jsonFile('config/fuji-institutional.json');
  publicConfig = {
    ...baseline,
    owner: owner.address,
    registrar: registrar.address,
    roles,
  };
  catalog = anvilCatalog();
});

after(() => {
  anvil?.kill('SIGTERM');
  rmSync(root, { recursive: true, force: true });
});

test('public Fuji addresses keep EIP-55 checksums and preserve the historical registry', () => {
  const config = jsonFile('config/fuji-institutional.json');
  const validated = validatePublicPlan(config);
  assert.equal(validated.owner, '0xb629DC2F437108C7950fD811b11ad2269F902A2B');
  assert.equal(validated.registrar, '0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4');
  assert.equal(validated.roles.requester, '0x14099E209BA3De3bCf7D22E87F87314513ae0a86');
  assert.equal(validated.roles.source, '0xFa282107229Dcb94Acb913cC1d4e0442734F4c23');
  assert.equal(validated.roles.receiver, '0x7bef022Aa82B252f863d3072266def58D54D29bF');
  assert.equal(validated.roles.reviewer, '0xc8ee8beD45AfbdFCb17caDE60aa1FE717B25B73C');
  assert.equal(validated.roles.verifier, '0xD84228dAC7635B57c9543955014eb61976EABcF5');
  assert.equal(validated.rolesComplete, true);
  assert.equal(new Set([validated.owner, validated.registrar, ...Object.values(validated.roles)]).size, 7);
  assert.equal(config.organizations.requester, '0xe5ef6052e6d155b5ec501fcee8698bd79c3410976f57b1161c79fc0e7c1b7d25');
  assert.equal(config.organizations.source, '0x0ccafaebac970729b4c95701e3bf155f667eea5525f0bfd1b9a75b527b2513b5');
  assert.equal(config.organizations.recipient, '0x13724e82008cd4aef08fbb12602c0e0ed2ebbaec43d9bbee38250fc67c418ce4');
  assert.equal(config.historicalDocumentRegistry.address, '0x80F5ec1E80f227438d490A22c522aC94c1Ed086c');
  assert.equal(jsonFile('config/profiles.json').activeProfile, 'fuji-c-chain');
  assert.match(canonicalPlanHash(config), /^[0-9a-f]{64}$/);
  const publicText = JSON.stringify(config);
  assert.equal(/privateKey|mnemonic|Pablo|Alejandro/i.test(publicText), false);
  assert.equal(Object.hasOwn(config, 'privateKey'), false);
  assert.equal(config.custody.ownerPassword, 'interactive-tty');
});

test('preflight on Anvil is read-only, distinguishes loopback and never needs a password', async () => {
  const report = await preflight({ catalog, publicConfig, env, allowAnvil: true });
  assert.equal(report.status, 'prepare_only');
  assert.equal(report.gate, 'PREPARE_ONLY');
  assert.equal(report.signed, false);
  assert.equal(report.broadcast, false);
  assert.equal(report.rpcKind, 'anvil-loopback');
  assert.equal(report.chainId, 43113);
  assert.equal(report.plan.length, 15);
  assert.equal(report.custody.owner.unlocked, false);
  assert.equal(report.custody.registrar.unlocked, false);
  assert.equal(await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest']), '0x0');
});

test('wrong chain, HTTP remoto and role collision are rejected before signing', async () => {
  await assert.rejects(
    preflight({ catalog: anvilCatalog(rpcUrl, { chainId: 43114 }), publicConfig, env, allowAnvil: true }),
    { code: 'FUJI_ONLY' },
  );
  await assert.rejects(
    preflight({
      catalog: anvilCatalog('http://example.invalid/rpc'), publicConfig, env, allowAnvil: true,
    }),
    { code: 'HTTPS_RPC_REQUIRED' },
  );
  await assert.rejects(
    preflight({
      catalog, env, allowAnvil: true,
      publicConfig: { ...publicConfig, roles: { ...publicConfig.roles, verifier: publicConfig.owner } },
    }),
    { code: 'ROLE_MUST_NOT_MATCH_OWNER_OR_REGISTRAR' },
  );
});

test('Fuji deploy remains PREPARE_ONLY and does not unlock or broadcast', async () => {
  const fujiCatalog = {
    activeProfile: 'fuji-c-chain',
    profiles: {
      'fuji-c-chain': jsonFile('config/profiles.json').profiles['fuji-c-chain'],
      'fuji-fojasia-institutional': {
        ...jsonFile('config/profiles.json').profiles['fuji-fojasia-institutional'],
        journal: join(root, 'fuji-blocked.sqlite'),
      },
    },
  };
  await assert.rejects(
    deployInstitutional({
      catalog: fujiCatalog, publicConfig, env: { ...env, [AUTHORIZATION_ENV]: '' },
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'PREPARE_ONLY' },
  );
});

test('mismatched owner keystore, insecure permissions and missing gas fail closed', async () => {
  const other = Wallet.createRandom();
  const otherKey = await writeKeystore(other, secrets.ownerPassword, 'other-owner.json');
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig, allowAnvil: true,
      env: { ...env, FOJASIA_OWNER_KEYSTORE: otherKey },
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'OWNER_KEYSTORE_ADDRESS_MISMATCH' },
  );
  chmodSync(env.FOJASIA_OWNER_KEYSTORE, 0o644);
  await assert.rejects(
    preflight({ catalog, publicConfig, env, allowAnvil: true }),
    { code: 'INSECURE_SECRET_FILE' },
  );
  chmodSync(env.FOJASIA_OWNER_KEYSTORE, 0o600);

  const poor = Wallet.createRandom();
  const poorKey = await writeKeystore(poor, secrets.ownerPassword, 'poor-owner.json');
  const poorConfig = { ...publicConfig, owner: poor.address };
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig: poorConfig, allowAnvil: true,
      env: { ...env, FOJASIA_OWNER_KEYSTORE: poorKey },
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'INSUFFICIENT_TEST_AVAX' },
  );
});

test('controlled Anvil deploy writes 15 operations, unique finalizer and isolated journal', async () => {
  const local = anvilCatalog();
  const descriptor = await deployInstitutional({
    catalog: local, publicConfig, env, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
  });
  assert.equal(descriptor.status, 'ok');
  assert.equal(descriptor.steps.length, 15);
  assert.equal(descriptor.finalizer.configuredOnce, true);
  assert.equal(descriptor.contracts.DocumentRegistry.address === descriptor.historicalDocumentRegistry.address, false);
  assert.equal(descriptor.activeProfileUnchanged, 'fuji-c-chain');
  const nonceOwner = Number(await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest']));
  const nonceRegistrar = Number(await rpc('eth_getTransactionCount', [publicConfig.registrar, 'latest']));
  assert.equal(nonceOwner, 14);
  assert.equal(nonceRegistrar, 1);

  const replay = await deployInstitutional({
    catalog: local, publicConfig, env, allowAnvil: true,
    readOwnerPassword: async () => { throw new Error('replay must not unlock'); },
  });
  assert.equal(replay.status, 'ok');
  assert.equal(replay.steps[0].txHash, descriptor.steps[0].txHash);
  assert.equal(Number(await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest'])), 14);
});

test('timeout after submit resumes the same hash without a second deployment', async () => {
  const owner = Wallet.createRandom();
  const registrar = Wallet.createRandom();
  const roles = {
    requester: Wallet.createRandom().address, source: Wallet.createRandom().address,
    receiver: Wallet.createRandom().address, reviewer: Wallet.createRandom().address,
    verifier: Wallet.createRandom().address,
  };
  const ownerKey = await writeKeystore(owner, secrets.ownerPassword, 'timeout-owner.json');
  const registrarKey = await writeKeystore(registrar, secrets.registrarPassword, 'timeout-registrar.json');
  await rpc('anvil_setBalance', [owner.address, '0x56bc75e2d63100000']);
  await rpc('anvil_setBalance', [registrar.address, '0x56bc75e2d63100000']);
  const local = anvilCatalog();
  const config = { ...publicConfig, owner: owner.address, registrar: registrar.address, roles };
  const localEnv = { ...env, FOJASIA_OWNER_KEYSTORE: ownerKey, FOJASIA_KEYSTORE: registrarKey };
  const first = await deployInstitutional({
    catalog: local, publicConfig: config, env: localEnv, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
    simulateTimeoutAfterSubmit: 'ParticipantRegistry.deploy',
  });
  assert.equal(first.status, 'incomplete');
  assert.equal(first.reason, 'SIMULATED_POST_SUBMIT_TIMEOUT');
  const txHash = first.steps[0].txHash;
  const resumed = await resumeInstitutional({
    catalog: local, publicConfig: config, env: localEnv, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
  });
  assert.equal(resumed.status, 'ok');
  assert.equal(resumed.steps[0].txHash, txHash);
  assert.equal(Number(await rpc('eth_getTransactionCount', [owner.address, 'latest'])), 14);
  const code = await rpc('eth_getCode', [resumed.contracts.ParticipantRegistry.address, 'latest']);
  assert.ok(code.length > 2);
});

test('CLI source never accepts password flags or prints key material', () => {
  const source = readFileSync('scripts/deploy-fuji.mjs', 'utf8') + readFileSync('src/fuji-institutional.mjs', 'utf8');
  assert.equal(source.includes('--password'), false);
  assert.equal(source.includes('privateKey'), false);
  mkdirSync(join(root, 'ok'), { recursive: true, mode: 0o700 });
});
