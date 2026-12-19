import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { randomBytes } from 'node:crypto';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import {
  Contract, ContractFactory, JsonRpcProvider, hexlify, keccak256, sha256, toUtf8Bytes,
} from 'ethers';
import { compileFlow } from '../scripts/build-flow.mjs';
import { artifact } from '../src/common.mjs';
import { decodeDecision, decodeManifest, observeInstitutional } from '../src/observe-institutional.mjs';

const Role = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const opaque = () => hexlify(randomBytes(32));
const documentBytes = toUtf8Bytes('FIA-080-R3 / documento sintetico de ensayo');
const root = mkdtempSync(join(tmpdir(), 'fojasia-observe-'));
let processAnvil, provider, signers, compiled, rpcUrl, fixture, contracts;

async function deploy(name, signer, ...args) {
  const source = name === 'DocumentRegistry' ? artifact : compiled[name];
  const instance = await new ContractFactory(source.abi, source.bytecode, signer).deploy(...args);
  return instance.waitForDeployment();
}

async function mined(transaction) {
  const receipt = await (await transaction).wait();
  assert.equal(receipt.status, 1);
  return receipt;
}

async function codeHashOf(contract) {
  return keccak256(await provider.getCode(await contract.getAddress()));
}

function options() {
  return { deployment: fixture.deployment, profiles: fixture.profiles, smoke: null };
}

async function observe(ids = {}) {
  return observeInstitutional(ids, process.env, options());
}

before(async () => {
  compiled = compileFlow();
  const socket = createServer();
  await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
  const port = socket.address().port;
  await new Promise((resolve, reject) => socket.close(error => error ? reject(error) : resolve()));
  rpcUrl = `http://127.0.0.1:${port}`;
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
  for (const [i, role] of ['admin', 'requester', 'source', 'receiver', 'reviewer', 'verifier', 'registrar'].entries()) {
    accounts[role] = await provider.getSigner(i);
  }
  signers = accounts;
  const registrar = signers.registrar;

  const participants = await deploy('ParticipantRegistry', signers.admin, signers.admin.address);
  const organizations = { requester: opaque(), source: opaque(), recipient: opaque() };
  for (const id of Object.values(organizations)) await mined(participants.addOrganization(id));
  for (const [role, organization] of Object.entries({
    requester: organizations.requester, source: organizations.source, receiver: organizations.recipient,
    reviewer: organizations.recipient, verifier: organizations.recipient,
  })) {
    await mined(participants.setRole(organization, signers[role].address, Role[role], true));
  }
  const handoffs = await deploy('HandoffRegistry', signers.admin, participants);
  const cases = await deploy('CaseRegistry', signers.admin, participants);
  const approvals = await deploy('ApprovalRegistry', signers.admin, cases, handoffs);
  const documents = await deploy('DocumentRegistry', signers.admin, await registrar.getAddress());
  const manifests = await deploy('ManifestRegistry', signers.admin, documents, approvals);
  await mined(cases.setFinalizer(manifests));
  contracts = { participants, organizations, handoffs, cases, approvals, documents, manifests };

  const names = [
    'ParticipantRegistry', 'HandoffRegistry', 'DocumentRegistry',
    'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry',
  ];
  const deployed = {
    ParticipantRegistry: participants, HandoffRegistry: handoffs, DocumentRegistry: documents,
    CaseRegistry: cases, ApprovalRegistry: approvals, ManifestRegistry: manifests,
  };
  fixture = {
    profiles: {
      activeProfile: 'fuji-c-chain',
      profiles: {
        'fuji-c-chain': { chainId: 43113, rpcUrl, rpcTimeoutMs: 2000 },
        'fuji-fojasia-institutional': { chainId: 43113, rpcUrl, rpcTimeoutMs: 2000 },
      },
    },
    deployment: {
      chainId: 43113, activated: false, environment: 'anvil',
      deploymentId: 'anvil-fia-080-r3', rpcProfileId: 'fuji-fojasia-institutional',
      owner: signers.admin.address, registrar: await registrar.getAddress(),
      organizations,
      roles: {
        requester: signers.requester.address, source: signers.source.address,
        receiver: signers.receiver.address, reviewer: signers.reviewer.address,
        verifier: signers.verifier.address,
      },
      historicalDocumentRegistry: { address: signers.verifier.address },
      contracts: Object.fromEntries(await Promise.all(names.map(async name => [name, {
        address: await deployed[name].getAddress(),
        codeHash: await codeHashOf(deployed[name]),
        contractVersion: name === 'DocumentRegistry' ? '1.0.0' : 'fj-0001',
        abiVersion: '1.0.0',
      }]))),
      abis: {
        ParticipantRegistry: compiled.ParticipantRegistry.abi,
        HandoffRegistry: compiled.HandoffRegistry.abi,
        DocumentRegistry: artifact.abi,
        CaseRegistry: compiled.CaseRegistry.abi,
        ApprovalRegistry: compiled.ApprovalRegistry.abi,
        ManifestRegistry: compiled.ManifestRegistry.abi,
      },
    },
  };
  writeFileSync(join(root, 'fixture.json'), JSON.stringify(fixture, null, 2));
});

after(() => {
  provider?.destroy();
  processAnvil?.kill();
  rmSync(root, { recursive: true, force: true });
});

test('canonical ABI helpers decode flat decisions and manifests', () => {
  const decision = decodeDecision(['0x' + '11'.repeat(20), true, 99n]);
  assert.equal(decision.approved, true);
  assert.equal(decision.expiresAt, 99n);
  const manifest = decodeManifest([1n, '0x' + '22'.repeat(32), '0x' + '33'.repeat(32), '0x' + '44'.repeat(32)]);
  assert.equal(manifest.version, 1n);
  assert.equal(manifest.digest, '0x' + '44'.repeat(32));
});

test('observer reports missing case, handoff, decision and manifest without treating RPC success as case confirmation', async () => {
  const missing = { caseId: opaque(), handoffId: opaque() };
  const snapshot = await observe(missing);
  assert.equal(snapshot.integrity, 'matched');
  assert.equal(snapshot.binding, 'bound');
  assert.equal(snapshot.case.status, 'pending_registration');
  assert.equal(snapshot.handoff.status, 'pending_registration');
  assert.equal(snapshot.approval.status, 'pending_registration');
  assert.equal(snapshot.manifest.status, 'pending_registration');
  assert.equal(snapshot.case.confirmed, false);
  assert.ok(snapshot.blockNumber > 0);
  assert.equal(snapshot.observationScope, 'single-block');
  assert.ok(snapshot.blockHash);
  assert.ok(snapshot.observedAt);
});

test('observer follows open, delivered, acknowledged, rejected, approved, expired, confirmed and closed states', async () => {
  const { cases, handoffs, approvals, documents, manifests, organizations } = contracts;
  const digest = sha256(documentBytes);
  const documentReference = keccak256(toUtf8Bytes('fojasia:1:document_version:ev-' + 'ab'.repeat(16)));
  const manifestReference = keccak256(toUtf8Bytes('fojasia:1:manifest:ev-' + 'cd'.repeat(16)));

  const openId = opaque();
  await mined(cases.connect(signers.requester).open(openId, organizations.requester, organizations.source, organizations.recipient));
  const opened = await observe({ caseId: openId });
  assert.equal(opened.case.status, 'open');
  assert.equal(opened.case.confirmed, true);

  const deliveredId = opaque();
  const deliveredHandoff = opaque();
  await mined(cases.connect(signers.requester).open(deliveredId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    deliveredHandoff, deliveredId, 1, organizations.source, organizations.recipient, documentReference, digest,
  ));
  const delivered = await observe({ caseId: deliveredId, handoffId: deliveredHandoff });
  assert.equal(delivered.handoff.status, 'delivered');

  await mined(handoffs.connect(signers.receiver).acknowledge(deliveredHandoff));
  const acknowledged = await observe({ caseId: deliveredId, handoffId: deliveredHandoff });
  assert.equal(acknowledged.handoff.status, 'acknowledged');
  assert.equal(acknowledged.approval.status, 'pending_registration');

  const rejectedId = opaque();
  const rejectedHandoff = opaque();
  await mined(cases.connect(signers.requester).open(rejectedId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    rejectedHandoff, rejectedId, 1, organizations.source, organizations.recipient, documentReference, digest,
  ));
  await mined(handoffs.connect(signers.receiver).acknowledge(rejectedHandoff));
  const expiresAt = BigInt((await provider.getBlock('latest')).timestamp) + 3600n;
  await mined(approvals.connect(signers.reviewer).decide(rejectedHandoff, false, expiresAt));
  const rejected = await observe({ caseId: rejectedId, handoffId: rejectedHandoff });
  assert.equal(rejected.approval.status, 'rejected');
  assert.equal(rejected.approval.approved, false);
  assert.equal(rejected.case.status, 'open');

  const approvedId = opaque();
  const approvedHandoff = opaque();
  await mined(cases.connect(signers.requester).open(approvedId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    approvedHandoff, approvedId, 1, organizations.source, organizations.recipient, documentReference, digest,
  ));
  await mined(handoffs.connect(signers.receiver).acknowledge(approvedHandoff));
  await mined(approvals.connect(signers.reviewer).decide(approvedHandoff, true, expiresAt));
  const approved = await observe({ caseId: approvedId, handoffId: approvedHandoff });
  assert.equal(approved.approval.status, 'approved');
  assert.equal(approved.documents.expediente.status, 'pending_registration');

  await mined(documents.connect(signers.registrar).register(documentReference, 1, digest));
  const confirmedDocument = await observe({ caseId: approvedId, handoffId: approvedHandoff });
  assert.equal(confirmedDocument.documents.expediente.status, 'confirmed');

  const preimage = await manifests.manifestBytes(approvedHandoff, manifestReference);
  const manifestDigest = sha256(preimage);
  await mined(documents.connect(signers.registrar).register(manifestReference, 1, manifestDigest));
  const missingManifest = await observe({ caseId: approvedId, handoffId: approvedHandoff });
  assert.equal(missingManifest.manifest.status, 'pending_registration');
  await mined(manifests.connect(signers.reviewer).finalize(approvedId, 1, approvedHandoff, manifestReference));
  const closed = await observe({ caseId: approvedId, handoffId: approvedHandoff });
  assert.equal(closed.case.status, 'closed');
  assert.equal(closed.manifest.status, 'closed');
  assert.equal(closed.manifest.confirmed, true);
  assert.equal(closed.manifest.digest, manifestDigest);

  const expiredId = opaque();
  const expiredHandoff = opaque();
  await mined(cases.connect(signers.requester).open(expiredId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    expiredHandoff, expiredId, 1, organizations.source, organizations.recipient, documentReference, digest,
  ));
  await mined(handoffs.connect(signers.receiver).acknowledge(expiredHandoff));
  const shortExpiry = BigInt((await provider.getBlock('latest')).timestamp) + 30n;
  await mined(approvals.connect(signers.reviewer).decide(expiredHandoff, true, shortExpiry));
  await provider.send('evm_setNextBlockTimestamp', [Number(shortExpiry)]);
  await provider.send('evm_mine', []);
  const expired = await observe({ caseId: expiredId, handoffId: expiredHandoff });
  assert.equal(expired.approval.status, 'expired');

  const inactiveId = opaque();
  const inactiveHandoff = opaque();
  await mined(cases.connect(signers.requester).open(inactiveId, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    inactiveHandoff, inactiveId, 1, organizations.source, organizations.recipient, documentReference, digest,
  ));
  await mined(handoffs.connect(signers.receiver).acknowledge(inactiveHandoff));
  const laterExpiry = BigInt((await provider.getBlock('latest')).timestamp) + 3600n;
  await mined(approvals.connect(signers.reviewer).decide(inactiveHandoff, true, laterExpiry));
  await mined(contracts.participants.setRole(organizations.recipient, signers.reviewer.address, Role.reviewer, false));
  await assert.rejects(
    observe({ caseId: inactiveId, handoffId: inactiveHandoff }),
    { code: 'DEPLOYMENT_MISMATCH' },
  );
  await mined(contracts.participants.setRole(organizations.recipient, signers.reviewer.address, Role.reviewer, true));
  const restored = await observe({ caseId: inactiveId, handoffId: inactiveHandoff });
  assert.equal(restored.approval.status, 'approved');

  await assert.rejects(
    observe({ caseId: approvedId, handoffId: rejectedHandoff }),
    { code: 'BINDING_MISMATCH' },
  );

  const absentCase = opaque();
  await assert.rejects(
    observe({ caseId: absentCase, handoffId: approvedHandoff }),
    { code: 'BINDING_MISMATCH' },
  );

  const foreignReference = keccak256(toUtf8Bytes('fojasia:1:document_version:ev-' + 'ee'.repeat(16)));
  const mismatchedHandoff = opaque();
  const mismatchedCase = opaque();
  await mined(cases.connect(signers.requester).open(mismatchedCase, organizations.requester, organizations.source, organizations.recipient));
  await mined(handoffs.connect(signers.source).deliver(
    mismatchedHandoff, mismatchedCase, 1, organizations.source, organizations.recipient, foreignReference, digest,
  ));
  await mined(documents.connect(signers.registrar).register(foreignReference, 1, keccak256(toUtf8Bytes('otra-huella'))));
  const mismatched = await observe({ caseId: mismatchedCase, handoffId: mismatchedHandoff });
  assert.equal(mismatched.documents.expediente.status, 'mismatch');
  assert.equal(mismatched.documents.expediente.confirmed, false);
});

test('descriptor mismatch is not reported as a confirmed observation', async () => {
  const mismatched = structuredClone(fixture.deployment);
  mismatched.owner = signers.verifier.address;
  await assert.rejects(
    observeInstitutional({}, process.env, { deployment: mismatched, profiles: fixture.profiles, smoke: null }),
    { code: 'DEPLOYMENT_MISMATCH' },
  );
});
