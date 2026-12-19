import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { createServer as createHttpServer } from 'node:http';
import {
  chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { Wallet, encryptKeystoreJson, getCreateAddress, keccak256, parseEther } from 'ethers';
import { fingerprint, jsonFile } from '../src/common.mjs';
import { InstitutionalJournal, recoverAbandonedLock } from '../src/fuji-journal.mjs';
import {
  AUTHORIZATION_FILE_ENV, E2E_SCENARIOS, artifactHash, canonicalPlanHash, currentCommit,
  deployInstitutional, preflight, projectedE2eBudget, rebroadcastInstitutional, resumeInstitutional,
  validatePublicPlan,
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
        chainId: 43113, rpcUrl: url, rpcTimeoutMs: 2000, confirmationTimeoutMs: 1500,
        maxTransactionFeeAvax: '0.01', journal: join(root, `journal-${Math.random().toString(16).slice(2)}.sqlite`),
        ...overrides,
      },
    },
  };
}

async function fundedActors() {
  const owner = Wallet.createRandom();
  const registrar = Wallet.createRandom();
  const roles = {
    requester: Wallet.createRandom().address, source: Wallet.createRandom().address,
    receiver: Wallet.createRandom().address, reviewer: Wallet.createRandom().address,
    verifier: Wallet.createRandom().address,
  };
  const ownerKey = await writeKeystore(owner, secrets.ownerPassword, `owner-${owner.address.slice(2, 8)}.json`);
  const registrarKey = await writeKeystore(registrar, secrets.registrarPassword, `registrar-${registrar.address.slice(2, 8)}.json`);
  await rpc('anvil_setBalance', [owner.address, '0x56bc75e2d63100000']);
  await rpc('anvil_setBalance', [registrar.address, '0x56bc75e2d63100000']);
  return {
    config: { ...publicConfig, owner: owner.address, registrar: registrar.address, roles },
    env: { ...env, FOJASIA_OWNER_KEYSTORE: ownerKey, FOJASIA_KEYSTORE: registrarKey },
    owner, registrar,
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
  publicConfig = { ...jsonFile('config/fuji-institutional.json'), owner: owner.address, registrar: registrar.address, roles };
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
  assert.equal(validated.roles.reviewer, '0x918263ab70a889540DD8d0B7c841d5f7b56d42C5');
  assert.equal(validated.rolesComplete, true);
  assert.equal(new Set([validated.owner, validated.registrar, ...Object.values(validated.roles)]).size, 7);
  assert.equal(config.historicalDocumentRegistry.address, '0x80F5ec1E80f227438d490A22c522aC94c1Ed086c');
  assert.equal(jsonFile('config/profiles.json').activeProfile, 'fuji-c-chain');
  assert.match(canonicalPlanHash(config), /^[0-9a-f]{64}$/);
  assert.equal(/privateKey|mnemonic|Pablo|Alejandro/i.test(JSON.stringify(config)), false);
});

test('F01 preflight inspects keystores without decrypting and deploy rejects custody failures without signing', async () => {
  const report = await preflight({ catalog, publicConfig, env, allowAnvil: true });
  assert.equal(report.custody.owner.unlocked, false);
  assert.equal(report.custody.registrar.unlocked, false);
  assert.equal(report.signed, false);
  const nonceBefore = await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest']);

  const tampered = JSON.parse(readFileSync(env.FOJASIA_OWNER_KEYSTORE, 'utf8'));
  tampered.address = Wallet.createRandom().address.slice(2);
  const tamperedPath = join(root, 'tampered-owner.json');
  writeFileSync(tamperedPath, JSON.stringify(tampered), { mode: 0o600 });
  await assert.rejects(
    preflight({ catalog, publicConfig, env: { ...env, FOJASIA_OWNER_KEYSTORE: tamperedPath }, allowAnvil: true }),
    { code: 'OWNER_KEYSTORE_ADDRESS_MISMATCH' },
  );

  const other = Wallet.createRandom();
  const disguised = JSON.parse(await encryptKeystoreJson(
    { address: other.address, privateKey: other.privateKey }, secrets.ownerPassword, { scrypt: { N: 1024, r: 8, p: 1 } },
  ));
  disguised.address = publicConfig.owner.slice(2);
  const disguisedPath = join(root, 'disguised-owner.json');
  writeFileSync(disguisedPath, JSON.stringify(disguised), { mode: 0o600 });
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig, allowAnvil: true,
      env: { ...env, FOJASIA_OWNER_KEYSTORE: disguisedPath },
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'OWNER_DERIVED_ADDRESS_MISMATCH' },
  );
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig, env, allowAnvil: true,
      readOwnerPassword: async () => 'wrong-password',
    }),
    { code: 'OWNER_UNLOCK_FAILED' },
  );
  assert.equal(await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest']), nonceBefore);
});

test('F02 Fuji writes stay PREPARE_ONLY and reject mismatched local authorization before signing', async () => {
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
      catalog: fujiCatalog, publicConfig, env,
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'PREPARE_ONLY' },
  );
  const authPath = join(root, 'fake-auth.json');
  writeFileSync(authPath, JSON.stringify({
    schemaVersion: '1.0.0', issue: 77, commit: currentCommit(), planHash: '00'.repeat(32),
    artifactHash: artifactHash(), chainId: 43113, profileId: 'fuji-fojasia-institutional',
    rpcUrl: 'https://api.avax-test.network/ext/bc/C/rpc', owner: publicConfig.owner,
    registrar: publicConfig.registrar, operations: [], budget: {}, expiresAt: '2099-01-01T00:00:00.000Z',
  }), { mode: 0o600 });
  await assert.rejects(
    deployInstitutional({
      catalog: fujiCatalog, publicConfig: jsonFile('config/fuji-institutional.json'),
      env: { ...env, [AUTHORIZATION_FILE_ENV]: authPath },
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'AUTHORIZATION_PLAN_MISMATCH' },
  );
});

test('wrong chain, remote HTTP and role collision fail before signing', async () => {
  await assert.rejects(
    preflight({ catalog: anvilCatalog(rpcUrl, { chainId: 43114 }), publicConfig, env, allowAnvil: true }),
    { code: 'FUJI_ONLY' },
  );
  await assert.rejects(
    preflight({ catalog: anvilCatalog('http://example.invalid/rpc'), publicConfig, env, allowAnvil: true }),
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

function journalBinding(planHash, environment = 'anvil') {
  return {
    planHash, deploymentId: 'dep-1', artifactHash: 'cc'.repeat(32), chainId: 43113,
    network: environment === 'fuji' ? 'avalanche-fuji-c-chain' : 'anvil-loopback',
    rpcProfileId: 'fuji-fojasia-institutional', environment,
  };
}

test('F04 journal rejects symlinks, foreign plans and concurrent locks', async () => {
  const journal = join(root, 'secure-journal.sqlite');
  const first = new InstitutionalJournal(journal, journalBinding('aa'.repeat(32)));
  assert.throws(() => new InstitutionalJournal(journal, journalBinding('aa'.repeat(32))), { code: 'JOURNAL_LOCKED' });
  const impostor = Object.create(InstitutionalJournal.prototype);
  impostor.lockPath = `${journal}.lock`;
  impostor.lockToken = 'foreign-token';
  impostor.lockFd = 1;
  assert.throws(() => impostor.unlock(), { code: 'JOURNAL_LOCK_NOT_OWNER' });
  assert.equal(existsSync(`${journal}.lock`), true);
  first.close();
  assert.throws(() => new InstitutionalJournal(journal, journalBinding('bb'.repeat(32))), { code: 'JOURNAL_PLAN_MISMATCH' });
  const envJournal = join(root, 'env-journal.sqlite');
  const anvilJournal = new InstitutionalJournal(envJournal, journalBinding('aa'.repeat(32), 'anvil'));
  anvilJournal.close();
  assert.throws(() => new InstitutionalJournal(envJournal, journalBinding('aa'.repeat(32), 'fuji')), { code: 'JOURNAL_ENVIRONMENT_MISMATCH' });
  const link = join(root, 'journal-link.sqlite');
  symlinkSync(journal, link);
  assert.throws(() => new InstitutionalJournal(link, journalBinding('aa'.repeat(32))), { code: 'INVALID_STATE_FILE' });
});

test('B03 two processes cannot hold the same journal lock', async () => {
  const journal = join(root, 'concurrent.sqlite');
  const child = spawn(process.execPath, ['--input-type=module', '-e', `
    import { InstitutionalJournal } from ${JSON.stringify(new URL('../src/fuji-journal.mjs', import.meta.url).href)};
    const store = new InstitutionalJournal(${JSON.stringify(journal)}, ${JSON.stringify(journalBinding('aa'.repeat(32)))});
    process.stdout.write('locked\\n');
    setInterval(() => {}, 1000);
  `], { stdio: ['ignore', 'pipe', 'inherit'] });
  await new Promise((resolve, reject) => {
    child.stdout.on('data', chunk => { if (String(chunk).includes('locked')) resolve(); });
    child.on('exit', code => reject(new Error(`locker exited ${code}`)));
  });
  assert.throws(() => new InstitutionalJournal(journal, journalBinding('aa'.repeat(32))), { code: 'JOURNAL_LOCKED' });
  child.kill('SIGTERM');
  await new Promise(resolve => child.on('exit', resolve));
  recoverAbandonedLock(journal);
});

test('controlled Anvil deploy writes 15 operations, gateway descriptor and unique finalizer', async () => {
  const local = anvilCatalog();
  const descriptor = await deployInstitutional({
    catalog: local, publicConfig, env, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
  });
  assert.equal(descriptor.status, 'ok');
  assert.equal(descriptor.steps.length, 15);
  assert.equal(descriptor.finalizer.configuredOnce, true);
  assert.equal(descriptor.documentRegistry.destination.rpcProfileId, 'fuji-fojasia-institutional');
  assert.equal(descriptor.documentRegistry.destination.contractVersion, '1.0.0');
  assert.equal(descriptor.documentRegistry.activated, false);
  assert.equal(descriptor.activeProfileUnchanged, 'fuji-c-chain');
  assert.equal(JSON.stringify(descriptor).includes('rawTransaction'), false);
  const replay = await deployInstitutional({
    catalog: local, publicConfig, env, allowAnvil: true,
    readOwnerPassword: async () => { throw new Error('replay must not unlock'); },
  });
  assert.equal(replay.steps[0].txHash, descriptor.steps[0].txHash);
  assert.equal(Number(await rpc('eth_getTransactionCount', [publicConfig.owner, 'latest'])), 14);
});

test('F03 resume reconciles timeout without unlocking or signing again', async () => {
  const actors = await fundedActors();
  const local = anvilCatalog();
  const first = await deployInstitutional({
    catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
    simulateTimeoutAfterSubmit: 'ParticipantRegistry.deploy',
  });
  assert.equal(first.status, 'incomplete');
  const txHash = first.steps[0].txHash;
  const resumed = await resumeInstitutional({
    catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
  });
  assert.equal(resumed.unlocked, false);
  assert.equal(resumed.signed, false);
  assert.equal(resumed.broadcast, false);
  assert.equal(resumed.steps[0].txHash, txHash);
  assert.equal(resumed.steps[0].state, 'confirmed');
  assert.equal(Number(await rpc('eth_getTransactionCount', [actors.owner.address, 'latest'])), 1);
  const continued = await deployInstitutional({
    catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
    readOwnerPassword: async () => secrets.ownerPassword,
  });
  assert.equal(continued.status, 'ok');
  assert.equal(continued.steps[0].txHash, txHash);
});

async function signedDeployOp(wallet, nonce = 0) {
  const data = '0x6001600155';
  const rawTransaction = await wallet.signTransaction({
    chainId: 43113, type: 0, nonce, gasLimit: 100000, gasPrice: 1n, data, value: 0,
  });
  const txHash = keccak256(rawTransaction);
  return {
    key: 'ParticipantRegistry.deploy',
    fingerprint: fingerprint({ key: 'ParticipantRegistry.deploy', data, from: wallet.address }),
    kind: 'deploy', state: 'uncertain', sender: wallet.address, nonce, data,
    destination: {
      chainId: 43113, contractAddress: getCreateAddress({ from: wallet.address, nonce }),
      rpcProfileId: 'fuji-fojasia-institutional',
    },
    operationId: '00000000-0000-4000-8000-000000000001', txHash, rawTransaction,
  };
}

async function withMockRpc(handler, run) {
  const writes = [];
  const server = createHttpServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = JSON.parse(Buffer.concat(chunks).toString());
    if (['eth_sendRawTransaction', 'eth_sendTransaction'].includes(body.method)) writes.push(body.method);
    const result = await handler(body.method, body.params ?? []);
    res.writeHead(200, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ jsonrpc: '2.0', id: body.id, result }));
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const url = `http://127.0.0.1:${server.address().port}`;
  try { return await run(url, writes); }
  finally { await new Promise(resolve => server.close(resolve)); }
}

function seedJournal(path, planHash, op) {
  const store = new InstitutionalJournal(path, {
    planHash, deploymentId: 'dep-mock', artifactHash: artifactHash(),
    chainId: 43113, network: 'anvil-loopback', rpcProfileId: 'fuji-fojasia-institutional', environment: 'anvil',
  });
  store.insert(op);
  store.close();
}

test('F03 resume reports pending, missing receipt, consumed nonce, reverted receipt and inconsistent journal', async () => {
  const op = await signedDeployOp(secrets.owner);
  const planHash = canonicalPlanHash(publicConfig);
  const blockHash = '0x' + 'ab'.repeat(32);

  const pendingPath = join(root, 'pending.sqlite');
  seedJournal(pendingPath, planHash, op);
  await withMockRpc(async method => {
    if (method === 'eth_chainId') return '0xa869';
    if (method === 'net_version') return '43113';
    if (method === 'eth_getTransactionReceipt') return null;
    if (method === 'eth_getTransactionCount') return '0x0';
    throw new Error(method);
  }, async (url, writes) => {
    const result = await resumeInstitutional({
      catalog: anvilCatalog(url, { journal: pendingPath }), publicConfig, env, allowAnvil: true,
    });
    assert.equal(result.signed, false);
    assert.equal(result.broadcast, false);
    assert.equal(result.steps[0].state, 'uncertain');
    assert.equal(result.steps[0].reason, 'RECEIPT_ABSENT');
    assert.deepEqual(writes, []);
  });

  const consumedPath = join(root, 'consumed.sqlite');
  seedJournal(consumedPath, planHash, { ...op });
  await withMockRpc(async method => {
    if (method === 'eth_chainId') return '0xa869';
    if (method === 'net_version') return '43113';
    if (method === 'eth_getTransactionReceipt') return null;
    if (method === 'eth_getTransactionCount') return '0x1';
    throw new Error(method);
  }, async url => {
    const result = await resumeInstitutional({
      catalog: anvilCatalog(url, { journal: consumedPath }), publicConfig, env, allowAnvil: true,
    });
    assert.equal(result.steps[0].state, 'inconsistent');
    assert.equal(result.steps[0].reason, 'NONCE_CONSUMED_WITHOUT_RECEIPT');
  });

  const revertedPath = join(root, 'reverted.sqlite');
  seedJournal(revertedPath, planHash, { ...op });
  await withMockRpc(async method => {
    if (method === 'eth_chainId') return '0xa869';
    if (method === 'net_version') return '43113';
    if (method === 'eth_getTransactionReceipt') {
      return { transactionHash: op.txHash, status: '0x0', blockHash, blockNumber: '0x1' };
    }
    throw new Error(method);
  }, async url => {
    const result = await resumeInstitutional({
      catalog: anvilCatalog(url, { journal: revertedPath }), publicConfig, env, allowAnvil: true,
    });
    assert.equal(result.steps[0].state, 'failed');
    assert.equal(result.steps[0].reason, 'TRANSACTION_REVERTED');
  });

  const inconsistentPath = join(root, 'inconsistent.sqlite');
  seedJournal(inconsistentPath, planHash, {
    ...op, state: 'confirmed',
    receipt: { txHash: op.txHash, blockNumber: 1, blockHash: '0x' + '11'.repeat(32), contractAddress: op.destination.contractAddress },
  });
  await withMockRpc(async method => {
    if (method === 'eth_chainId') return '0xa869';
    if (method === 'net_version') return '43113';
    if (method === 'eth_getTransactionReceipt') {
      return {
        transactionHash: op.txHash, status: '0x1', blockHash, blockNumber: '0x1',
        contractAddress: op.destination.contractAddress,
      };
    }
    if (method === 'eth_getBlockByNumber') return { hash: blockHash };
    if (method === 'eth_getTransactionByHash') {
      return { from: op.sender, nonce: '0x0', value: '0x0', input: op.data, to: null };
    }
    if (method === 'eth_getCode') return '0x6000';
    throw new Error(method);
  }, async url => {
    await assert.rejects(
      resumeInstitutional({
        catalog: anvilCatalog(url, { journal: inconsistentPath }), publicConfig, env, allowAnvil: true,
      }),
      { code: 'RECEIPT_MISMATCH' },
    );
  });
});

test('F05 deploy rejects insufficient Owner funds before signing', async () => {
  const actors = await fundedActors();
  await rpc('anvil_setBalance', [actors.owner.address, '0x1']);
  const nonceBefore = await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']);
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig: actors.config, env: actors.env, allowAnvil: true,
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'OWNER_TEST_AVAX_INSUFFICIENT' },
  );
  assert.equal(await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']), nonceBefore);
});

test('F05 E2E budget follows the effective writes of each scenario', () => {
  assert.deepEqual(E2E_SCENARIOS.rejection, {
    requester: 1, source: 1, receiver: 1, reviewer: 1, registrar: 0, verifier: 0, owner: 0,
  });
  assert.deepEqual(E2E_SCENARIOS.approval, {
    requester: 1, source: 1, receiver: 1, reviewer: 2, registrar: 2, verifier: 0, owner: 0,
  });
  const budget = projectedE2eBudget(160n);
  assert.equal(budget.kind, 'projected');
  assert.equal(budget.scenarios.rejection.fees.registrar.writes, 0);
  assert.equal(budget.scenarios.approval.fees.registrar.writes, 2);
  assert.equal(budget.twoE2e.source.writes, 2);
  assert.equal(budget.twoE2e.reviewer.writes, 3);
});

test('rebroadcast requires explicit authorization and resume never resends', async () => {
  await assert.rejects(
    rebroadcastInstitutional({ catalog, publicConfig, env, allowAnvil: true }),
    { code: 'REBROADCAST_AUTHORIZATION_REQUIRED' },
  );
});

test('B01 Registrar custody is validated before the first Owner signature', async () => {
  const actors = await fundedActors();
  const ownerNonce = await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']);
  const registrarNonce = await rpc('eth_getTransactionCount', [actors.registrar.address, 'latest']);
  const badPassword = join(root, `bad-registrar-${actors.registrar.address.slice(2, 8)}.password`);
  writeFileSync(badPassword, 'wrong-registrar-password', { mode: 0o600 });
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig: actors.config, allowAnvil: true,
      env: { ...actors.env, FOJASIA_PASSWORD_FILE: badPassword },
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'SIGNER_UNLOCK_FAILED' },
  );
  assert.equal(await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']), ownerNonce);
  assert.equal(await rpc('eth_getTransactionCount', [actors.registrar.address, 'latest']), registrarNonce);

  const other = Wallet.createRandom();
  const disguised = JSON.parse(await encryptKeystoreJson(
    { address: other.address, privateKey: other.privateKey }, secrets.registrarPassword, { scrypt: { N: 1024, r: 8, p: 1 } },
  ));
  disguised.address = actors.registrar.address.slice(2);
  const disguisedPath = join(root, `disguised-registrar-${actors.registrar.address.slice(2, 8)}.json`);
  writeFileSync(disguisedPath, JSON.stringify(disguised), { mode: 0o600 });
  await assert.rejects(
    deployInstitutional({
      catalog: anvilCatalog(), publicConfig: actors.config, allowAnvil: true,
      env: { ...actors.env, FOJASIA_KEYSTORE: disguisedPath },
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'REGISTRAR_DERIVED_ADDRESS_MISMATCH' },
  );
  assert.equal(await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']), ownerNonce);
  assert.equal(await rpc('eth_getTransactionCount', [actors.registrar.address, 'latest']), registrarNonce);
});

test('B02 deploy does not rebroadcast a pending transaction; explicit rebroadcast keeps the hash', async () => {
  const actors = await fundedActors();
  const local = anvilCatalog();
  await rpc('evm_setAutomine', [false]);
  try {
    const first = await deployInstitutional({
      catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
      readOwnerPassword: async () => secrets.ownerPassword,
      simulateTimeoutAfterSubmit: 'ParticipantRegistry.deploy',
    });
    assert.equal(first.status, 'incomplete');
    const txHash = first.steps[0].txHash;
    const replay = await deployInstitutional({
      catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
      readOwnerPassword: async () => { throw new Error('pending deploy must not unlock'); },
    });
    assert.equal(replay.status, 'incomplete');
    assert.equal(replay.reason, 'REBROADCAST_REQUIRED');
    assert.equal(replay.steps[0].txHash, txHash);
    const resent = await rebroadcastInstitutional({
      catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true, authorizeRebroadcast: true,
    });
    assert.equal(resent.signed, false);
    assert.equal(resent.txHash ?? resent.steps[0].txHash, txHash);
    await rpc('evm_mine', []);
    const resumed = await resumeInstitutional({
      catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
    });
    assert.equal(resumed.steps[0].txHash, txHash);
    assert.equal(resumed.steps[0].state, 'confirmed');
    assert.equal(resumed.signed, false);
    assert.equal(resumed.broadcast, false);
  } finally {
    await rpc('evm_setAutomine', [true]);
    await rpc('evm_mine', []);
  }
});

test('B03 Fuji authorization rejects expiration, commit, artifacts and budget overflow', async () => {
  const fujiCatalog = {
    activeProfile: 'fuji-c-chain',
    profiles: {
      'fuji-c-chain': jsonFile('config/profiles.json').profiles['fuji-c-chain'],
      'fuji-fojasia-institutional': {
        ...jsonFile('config/profiles.json').profiles['fuji-fojasia-institutional'],
        journal: join(root, 'fuji-auth.sqlite'),
      },
    },
  };
  const realConfig = jsonFile('config/fuji-institutional.json');
  const baseAuth = {
    schemaVersion: '1.0.0', issue: 77, commit: currentCommit(), planHash: canonicalPlanHash(realConfig),
    artifactHash: artifactHash(), chainId: 43113, profileId: 'fuji-fojasia-institutional',
    rpcUrl: 'https://api.avax-test.network/ext/bc/C/rpc', owner: realConfig.owner,
    registrar: realConfig.registrar, operations: [
      'ParticipantRegistry.deploy', 'ParticipantRegistry.addOrganization.requester',
      'ParticipantRegistry.addOrganization.source', 'ParticipantRegistry.addOrganization.recipient',
      'ParticipantRegistry.setRole.requester', 'ParticipantRegistry.setRole.source',
      'ParticipantRegistry.setRole.receiver', 'ParticipantRegistry.setRole.reviewer',
      'ParticipantRegistry.setRole.verifier', 'HandoffRegistry.deploy', 'DocumentRegistry.deploy',
      'CaseRegistry.deploy', 'ApprovalRegistry.deploy', 'ManifestRegistry.deploy', 'CaseRegistry.setFinalizer',
    ],
    budget: {
      maxTransactionFeeAvax: '0.01', maxTotalFeeAvax: '0.15', ownerMaxFeeAvax: '0.14', registrarMaxFeeAvax: '0.01',
    },
    expiresAt: '2099-01-01T00:00:00.000Z',
  };
  const writeAuth = (name, value) => {
    const path = join(root, name);
    writeFileSync(path, JSON.stringify(value), { mode: 0o600 });
    return path;
  };
  await assert.rejects(
    deployInstitutional({
      catalog: fujiCatalog, publicConfig: realConfig,
      env: { ...env, [AUTHORIZATION_FILE_ENV]: writeAuth('expired-auth.json', { ...baseAuth, expiresAt: '2020-01-01T00:00:00.000Z' }) },
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'AUTHORIZATION_EXPIRED' },
  );
  await assert.rejects(
    deployInstitutional({
      catalog: fujiCatalog, publicConfig: realConfig,
      env: { ...env, [AUTHORIZATION_FILE_ENV]: writeAuth('commit-auth.json', { ...baseAuth, commit: '00'.repeat(20) }) },
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'AUTHORIZATION_COMMIT_MISMATCH' },
  );
  await assert.rejects(
    deployInstitutional({
      catalog: fujiCatalog, publicConfig: realConfig,
      env: { ...env, [AUTHORIZATION_FILE_ENV]: writeAuth('artifact-auth.json', { ...baseAuth, artifactHash: '11'.repeat(32) }) },
      readOwnerPassword: async () => { throw new Error('password must not be read'); },
    }),
    { code: 'AUTHORIZATION_ARTIFACT_MISMATCH' },
  );

  const actors = await fundedActors();
  const local = anvilCatalog();
  const journal = local.profiles['fuji-fojasia-institutional'].journal;
  const store = new InstitutionalJournal(journal, {
    planHash: canonicalPlanHash(actors.config), deploymentId: 'dep-budget', artifactHash: artifactHash(),
    chainId: 43113, network: 'anvil-loopback', rpcProfileId: 'fuji-fojasia-institutional', environment: 'anvil',
  });
  store.insert({
    key: 'budget.seed', fingerprint: 'seed', state: 'confirmed', sender: actors.owner.address, nonce: 99,
    data: '0x', destination: { chainId: 43113, contractAddress: actors.owner.address, rpcProfileId: 'fuji-fojasia-institutional' },
    feeWei: parseEther('0.15').toString(),
  });
  store.close();
  const nonceBefore = await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']);
  await assert.rejects(
    deployInstitutional({
      catalog: local, publicConfig: actors.config, env: actors.env, allowAnvil: true,
      readOwnerPassword: async () => secrets.ownerPassword,
    }),
    { code: 'OWNER_BUDGET_EXCEEDED' },
  );
  assert.equal(await rpc('eth_getTransactionCount', [actors.owner.address, 'latest']), nonceBefore);
});

test('CLI source never accepts password flags or prints key material', () => {
  const cli = readFileSync('scripts/deploy-fuji.mjs', 'utf8');
  const source = cli + readFileSync('src/fuji-institutional.mjs', 'utf8');
  assert.equal(cli.includes('--password'), false);
  assert.equal(source.includes('console.log(account'), false);
  assert.equal(source.includes('PUBLIC_OUTPUT_CONTAINS_SECRET'), true);
  mkdirSync(join(root, 'ok'), { recursive: true, mode: 0o700 });
});
