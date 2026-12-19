import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { randomBytes, randomUUID } from 'node:crypto';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import {
  Contract, ContractFactory, JsonRpcProvider, Wallet, encryptKeystoreJson, hexlify, sha256, toUtf8Bytes,
} from 'ethers';
import { compileFlow } from '../scripts/build-flow.mjs';
import { observeHandoff } from '../scripts/observe-handoff.mjs';
import { artifact, jsonFile, referenceId } from '../src/common.mjs';
import { verify, writeOperation } from '../src/gateway.mjs';
import { Store } from '../src/store.mjs';

const Role = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const opaque = () => hexlify(randomBytes(32));
const bytes = toUtf8Bytes('FJ-0001 / documento ficticio v1');
const changed = toUtf8Bytes('FJ-0001 / documento ficticio alterado');
const root = mkdtempSync(join(tmpdir(), 'fojasia-flow-'));
let processAnvil, provider, store, catalog, signerEnv, deployment, signers, compiled;

async function deploy(name, ...args) {
  const { abi, bytecode } = compiled[name];
  const instance = await new ContractFactory(abi, bytecode, signers.admin).deploy(...args);
  return instance.waitForDeployment();
}

async function mined(transaction) {
  const receipt = await (await transaction).wait();
  assert.equal(receipt.status, 1);
  return receipt;
}

function reverts(instance, method, errorName, ...args) {
  return assert.rejects(instance[method].staticCall(...args), error =>
    error.code === 'CALL_EXCEPTION' && error.revert?.name === errorName);
}

function request(kind, digest, ids, version = 1) {
  return {
    ...jsonFile('fixtures/synthetic-v1.json'),
    operationId: randomUUID(),
    sourceEventId: randomUUID(),
    idempotencyKey: randomUUID(),
    correlationId: ids.correlationId,
    scope: { organizationId: ids.organizationId, expedienteId: ids.expedienteId },
    evidence: {
      kind, reference: 'ev-' + randomBytes(16).toString('hex'), version, sha256: digest.slice(2), synthetic: true,
    },
  };
}

async function anchor(input) {
  const output = await writeOperation({ store, catalog, request: input, deployment, env: signerEnv });
  assert.equal(output.state, 'confirmed', output.reason);
  assert.equal(output.destination.chainId, 43113);
  assert.equal(output.destination.contractAddress, deployment.destination.contractAddress);
  assert.ok(output.receipt.txHash);
  return output;
}

before(async () => {
  compiled = compileFlow();
  const socket = createServer();
  await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
  const port = socket.address().port;
  await new Promise((resolve, reject) => socket.close(error => error ? reject(error) : resolve()));
  const rpcUrl = `http://127.0.0.1:${port}`;
  processAnvil = spawn(process.execPath, [
    'node_modules/@foundry-rs/anvil/bin.mjs', '--silent', '--host', '127.0.0.1', '--port', String(port),
    '--chain-id', '43113',
  ], { stdio: 'ignore' });
  let ready = false;
  for (let attempt = 0; attempt < 50; attempt++) {
    try {
      const response = await fetch(rpcUrl, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}',
        signal: AbortSignal.timeout(250),
      });
      ready = (await response.json()).result === '0xa869';
    } catch { /* Anvil startup */ }
    if (ready || processAnvil.exitCode !== null) break;
    await delay(100);
  }
  assert.ok(ready, 'Local Anvil failed to start');

  provider = new JsonRpcProvider(rpcUrl, 43113, { staticNetwork: true, pollingInterval: 75 });
  const accounts = {};
  for (const [i, role] of ['admin', 'requester', 'source', 'receiver', 'reviewer', 'verifier'].entries()) {
    accounts[role] = await provider.getSigner(i);
  }
  signers = accounts;
  assert.equal(new Set(Object.values(signers).map(signer => signer.address)).size, 6);

  const registrar = Wallet.createRandom();
  const password = randomUUID();
  const keyFile = join(root, 'signer.json');
  const passwordFile = join(root, 'password');
  writeFileSync(keyFile, await encryptKeystoreJson(registrar, password, { scrypt: { N: 1024, r: 8, p: 1 } }), { mode: 0o600 });
  writeFileSync(passwordFile, password, { mode: 0o600 });
  signerEnv = { FOJASIA_KEYSTORE: keyFile, FOJASIA_PASSWORD_FILE: passwordFile };
  await provider.send('anvil_setBalance', [registrar.address, '0x56bc75e2d63100000']);
  catalog = { activeProfile: 'local-anvil', profiles: {
    'local-anvil': { chainId: 43113, rpcUrl, rpcTimeoutMs: 1000, confirmationTimeoutMs: 5000 },
  } };
  store = new Store(join(root, 'operations.sqlite'));
  deployment = await writeOperation({ store, catalog, env: signerEnv });
  assert.equal(deployment.state, 'confirmed', deployment.reason);
});

after(() => {
  store?.close();
  provider?.destroy();
  processAnvil?.kill();
  rmSync(root, { recursive: true, force: true });
});

async function setup() {
  const participants = await deploy('ParticipantRegistry', signers.admin.address);
  const organizations = { requester: opaque(), source: opaque(), recipient: opaque() };
  for (const id of Object.values(organizations)) await mined(participants.addOrganization(id));
  for (const [role, organization] of Object.entries({
    requester: organizations.requester, source: organizations.source, receiver: organizations.recipient,
    reviewer: organizations.recipient, verifier: organizations.recipient,
  })) {
    await mined(participants.setRole(organization, signers[role].address, Role[role], true));
  }
  const handoffs = await deploy('HandoffRegistry', participants);
  const cases = await deploy('CaseRegistry', participants);
  const approvals = await deploy('ApprovalRegistry', cases, handoffs);
  const documents = new Contract(deployment.destination.contractAddress, artifact.abi, signers.verifier);
  const manifests = await deploy('ManifestRegistry', documents, approvals);
  await mined(cases.setFinalizer(manifests));
  return { participants, organizations, handoffs, cases, approvals, documents, manifests };
}

function newCase() {
  const context = { organizationId: randomUUID(), expedienteId: randomUUID(), correlationId: randomUUID() };
  const input = request('document_version', sha256(bytes), context);
  return { context, input, caseId: opaque(), handoffId: opaque(), version: 1 };
}

function deliveryArgs({ organizations }, { input, caseId, handoffId, version }) {
  return [
    handoffId, caseId, version, organizations.source, organizations.recipient, referenceId(input.evidence),
    '0x' + input.evidence.sha256,
  ];
}

async function openAndDeliver(contracts, run) {
  const { cases, handoffs, organizations } = contracts;
  await mined(cases.connect(signers.requester).open(run.caseId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(...deliveryArgs(contracts, run)));
  await mined(handoffs.connect(signers.receiver).acknowledge(run.handoffId));
}

async function deadline() {
  const block = await provider.send('eth_getBlockByNumber', ['latest', false]);
  return BigInt(block.timestamp) + 3600n;
}

test('stage 1: scoped roles, immutable delivery and idempotent acknowledgement', async () => {
  const contracts = await setup();
  const { participants, organizations, handoffs } = contracts;
  const run = newCase();
  const args = deliveryArgs(contracts, run);
  await mined(participants.setRole(organizations.requester, signers.reviewer.address, Role.receiver, true));
  assert.equal(await participants.hasRole(organizations.requester, signers.reviewer.address, Role.receiver), true);
  await reverts(handoffs.connect(signers.requester), 'deliver', 'Unauthorized', ...args);
  const delivery = await mined(handoffs.connect(signers.source).deliver(...args));
  assert.equal(delivery.logs.length, 1);
  const delivered = await handoffs.getHandoff(run.handoffId);
  assert.equal(await handoffs.connect(signers.source).deliver.staticCall(...args), false);
  const repeatedDelivery = await mined(handoffs.connect(signers.source).deliver(...args));
  assert.equal(repeatedDelivery.logs.length, 0);
  assert.deepEqual(Array.from(await handoffs.getHandoff(run.handoffId)), Array.from(delivered));
  await reverts(handoffs.connect(signers.source), 'deliver', 'HandoffConflict', ...args.slice(0, -1), opaque());
  await reverts(handoffs.connect(signers.reviewer), 'acknowledge', 'Unauthorized', run.handoffId);
  const acknowledgement = await mined(handoffs.connect(signers.receiver).acknowledge(run.handoffId));
  assert.equal(acknowledgement.logs.length, 1);
  const recorded = await handoffs.getHandoff(run.handoffId);
  assert.equal(recorded.acknowledgedBy, signers.receiver.address);
  assert.equal(await handoffs.connect(signers.receiver).acknowledge.staticCall(run.handoffId), false);
  const repeatedAcknowledgement = await mined(handoffs.connect(signers.receiver).acknowledge(run.handoffId));
  assert.equal(repeatedAcknowledgement.logs.length, 0);
  assert.deepEqual(Array.from(await handoffs.getHandoff(run.handoffId)), Array.from(recorded));
  const evidence = await anchor(run.input);
  assert.equal((await verify(catalog, evidence, sha256(bytes).slice(2), {})).status, 'match');
  assert.equal((await verify(catalog, evidence, sha256(changed).slice(2), {})).status, 'mismatch');
  await mined(participants.setRole(organizations.source, signers.source.address, Role.source, false));
  await reverts(handoffs.connect(signers.source), 'deliver', 'Unauthorized', opaque(), ...args.slice(1));
});

test('stage 2: requester and receiver cannot approve, and rejected or expired decisions cannot close', async () => {
  const contracts = await setup();
  const { approvals, cases, handoffs, manifests, organizations, participants } = contracts;
  const descriptor = {
    environment: 'anvil', chainId: 43113, rpcUrl: catalog.profiles['local-anvil'].rpcUrl,
    contracts: {
      CaseRegistry: { address: await cases.getAddress(), abi: compiled.CaseRegistry.abi },
      HandoffRegistry: { address: await handoffs.getAddress(), abi: compiled.HandoffRegistry.abi },
      ApprovalRegistry: { address: await approvals.getAddress(), abi: compiled.ApprovalRegistry.abi },
    },
  };
  const run = newCase();
  await assert.rejects(observeHandoff({ ...descriptor, environment: 'fuji-c-chain' }, run), { code: 'ANVIL_DESCRIPTOR_REQUIRED' });
  await assert.rejects(observeHandoff({ ...descriptor, rpcUrl: 'https://example.com' }, run), { code: 'ANVIL_LOOPBACK_REQUIRED' });
  await assert.rejects(observeHandoff(descriptor, run), { code: 'HANDOFF_SCOPE_MISMATCH' });
  await reverts(cases.connect(signers.source), 'open', 'Unauthorized',
    run.caseId, organizations.requester, organizations.source, organizations.recipient);
  await openAndDeliver(contracts, run);
  assert.equal((await observeHandoff(descriptor, run)).status, 'pending');
  await assert.rejects(observeHandoff(descriptor, { ...run, version: 2 }), { code: 'HANDOFF_SCOPE_MISMATCH' });
  const expiresAt = await deadline();
  for (const actor of [signers.requester, signers.receiver]) {
    await reverts(approvals.connect(actor), 'decide', 'Unauthorized', run.handoffId, true, expiresAt);
  }
  await mined(approvals.connect(signers.reviewer).decide(run.handoffId, false, expiresAt));
  const rejection = await observeHandoff(descriptor, run);
  assert.equal(rejection.status, 'rejected');
  assert.equal(rejection.source, organizations.source);
  assert.equal(rejection.recipient, organizations.recipient);
  await reverts(approvals.connect(signers.reviewer), 'decide', 'InvalidDecision', run.handoffId, true, expiresAt);
  await reverts(manifests.connect(signers.reviewer), 'finalize', 'InvalidManifest',
    run.caseId, 1, run.handoffId, opaque());
  assert.equal((await cases.getCase(run.caseId)).closedVersion, 0n);

  const expiredRun = newCase();
  await openAndDeliver(contracts, expiredRun);
  await assert.rejects(observeHandoff(descriptor, { ...run, caseId: expiredRun.caseId }), { code: 'HANDOFF_SCOPE_MISMATCH' });
  const foreignCaseRegistry = await deploy('CaseRegistry', participants);
  const wrongRegistry = { ...descriptor.contracts.CaseRegistry, address: await foreignCaseRegistry.getAddress() };
  const mismatched = { ...descriptor, contracts: { ...descriptor.contracts, CaseRegistry: wrongRegistry } };
  await assert.rejects(observeHandoff(mismatched, run), { code: 'REGISTRY_MISMATCH' });
  await reverts(approvals.connect(signers.reviewer), 'decide', 'InvalidDecision', expiredRun.handoffId, true, 1);
  await mined(approvals.connect(signers.reviewer).decide(expiredRun.handoffId, true, expiresAt));
  assert.equal((await observeHandoff(descriptor, expiredRun)).status, 'approved');
  await mined(participants.setRole(organizations.recipient, signers.reviewer.address, Role.reviewer, false));
  assert.equal((await observeHandoff(descriptor, expiredRun)).status, 'inactive');
  await mined(participants.setRole(organizations.recipient, signers.reviewer.address, Role.reviewer, true));
  await provider.send('evm_setNextBlockTimestamp', [Number(expiresAt)]);
  await provider.send('evm_mine', []);
  assert.equal(await approvals.isApproved(expiredRun.handoffId), false);
  assert.equal((await observeHandoff(descriptor, expiredRun)).status, 'expired');
});

test('stage 3: two five-wallet runs close only with an approved, matching pair of document and manifest anchors', async () => {
  const contracts = await setup();
  const { approvals, cases, documents, manifests, handoffs } = contracts;
  for (let attempt = 0; attempt < 2; attempt++) {
    const run = newCase();
    await openAndDeliver(contracts, run);
    assert.equal((await handoffs.getHandoff(run.handoffId)).deliveredBy, signers.source.address);
    await mined(approvals.connect(signers.reviewer).decide(run.handoffId, true, await deadline()));
    const manifest = request('manifest', sha256(bytes), run.context);
    const manifestReference = referenceId(manifest.evidence);
    const preimage = await manifests.manifestBytes(run.handoffId, manifestReference);
    manifest.evidence.sha256 = sha256(preimage).slice(2);

    await reverts(manifests.connect(signers.reviewer), 'finalize', 'InvalidManifest',
      opaque(), 1, run.handoffId, manifestReference);
    await reverts(manifests.connect(signers.reviewer), 'finalize', 'InvalidManifest',
      run.caseId, 2, run.handoffId, manifestReference);
    const args = [run.caseId, 1, run.handoffId, manifestReference];
    await reverts(manifests.connect(signers.verifier), 'finalize', 'Unauthorized', ...args);
    await reverts(manifests.connect(signers.reviewer), 'finalize', 'EvidenceNotRegistered', ...args);

    const documentEvidence = await anchor(run.input);
    await anchor({
      ...manifest, operationId: randomUUID(), idempotencyKey: randomUUID(), sourceEventId: randomUUID(),
      evidence: { ...manifest.evidence, version: 2 },
    });
    await reverts(manifests.connect(signers.reviewer), 'finalize', 'EvidenceNotRegistered', ...args);
    const manifestEvidence = await anchor(manifest);
    const pending = await verify(catalog, { ...manifestEvidence, state: 'uncertain' }, undefined, {});
    assert.deepEqual(pending, { status: 'not_verifiable', reason: 'REGISTRATION_PENDING' });
    await mined(manifests.connect(signers.reviewer).finalize(...args));
    const closedCase = await cases.connect(signers.verifier).getCase(run.caseId);
    const finalManifest = await manifests.connect(signers.verifier).manifests(run.caseId);
    assert.equal(closedCase.closedVersion, 1n);
    assert.equal(finalManifest.digest, sha256(preimage));
    assert.equal(await documents.getHash(referenceId(run.input.evidence), 1), sha256(bytes));
    assert.equal((await verify(catalog, documentEvidence, sha256(bytes).slice(2), {})).status, 'match');
    assert.equal((await verify(catalog, documentEvidence, sha256(changed).slice(2), {})).status, 'mismatch');
    assert.equal((await verify(catalog, manifestEvidence, sha256(preimage).slice(2), {})).status, 'match');
    await reverts(manifests.connect(signers.reviewer), 'finalize', 'InvalidManifest', ...args);
  }
});
