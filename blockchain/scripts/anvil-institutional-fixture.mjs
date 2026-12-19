/**
 * Fixture Anvil de solo ensayo. No firma en Fuji ni cambia activeProfile.
 */
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { randomBytes } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import {
  ContractFactory, JsonRpcProvider, hexlify, keccak256, sha256, toUtf8Bytes,
} from 'ethers';
import { compileFlow } from './build-flow.mjs';
import { artifact } from '../src/common.mjs';

const Role = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const opaque = () => hexlify(randomBytes(32));
const output = process.argv[2];
if (!output) throw new Error('fixture path required');

const compiled = compileFlow();
const socket = createServer();
await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
const port = socket.address().port;
await new Promise((resolve, reject) => socket.close(error => error ? reject(error) : resolve()));
const rpcUrl = `http://127.0.0.1:${port}`;
const processAnvil = spawn(process.execPath, [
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
if (!ready) {
  processAnvil.kill();
  throw new Error('Local Anvil failed to start');
}

const provider = new JsonRpcProvider(rpcUrl, 43113, { staticNetwork: true, pollingInterval: 75 });
const signers = {};
for (const [i, role] of ['admin', 'requester', 'source', 'receiver', 'reviewer', 'verifier', 'registrar'].entries()) {
  signers[role] = await provider.getSigner(i);
}

async function deploy(name, ...args) {
  const source = name === 'DocumentRegistry' ? artifact : compiled[name];
  const instance = await new ContractFactory(source.abi, source.bytecode, signers.admin).deploy(...args);
  return instance.waitForDeployment();
}
async function mined(transaction) {
  const receipt = await (await transaction).wait();
  if (receipt.status !== 1) throw new Error('fixture transaction failed');
}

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
const documents = await deploy('DocumentRegistry', await signers.registrar.getAddress());
const manifests = await deploy('ManifestRegistry', documents, approvals);
await mined(cases.setFinalizer(manifests));

const digest = sha256(toUtf8Bytes('FIA-080-R3 / expediente sintetico vinculado'));
const documentReference = keccak256(toUtf8Bytes('fojasia:1:document_version:ev-' + '11'.repeat(16)));
const pending = { caseId: opaque(), handoffId: opaque() };
const confirmed = { caseId: opaque(), handoffId: opaque() };
await mined(cases.connect(signers.requester).open(pending.caseId, organizations.requester, organizations.source, organizations.recipient));
await mined(cases.connect(signers.requester).open(confirmed.caseId, organizations.requester, organizations.source, organizations.recipient));
await mined(handoffs.connect(signers.source).deliver(
  confirmed.handoffId, confirmed.caseId, 1, organizations.source, organizations.recipient, documentReference, digest,
));
await mined(handoffs.connect(signers.receiver).acknowledge(confirmed.handoffId));
await mined(documents.connect(signers.registrar).register(documentReference, 1, digest));

const names = [
  'ParticipantRegistry', 'HandoffRegistry', 'DocumentRegistry',
  'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry',
];
const deployed = {
  ParticipantRegistry: participants, HandoffRegistry: handoffs, DocumentRegistry: documents,
  CaseRegistry: cases, ApprovalRegistry: approvals, ManifestRegistry: manifests,
};
const fixture = {
  profiles: {
    activeProfile: 'fuji-c-chain',
    profiles: {
      'fuji-c-chain': { chainId: 43113, rpcUrl, rpcTimeoutMs: 2000 },
      'fuji-fojasia-institutional': { chainId: 43113, rpcUrl, rpcTimeoutMs: 2000 },
    },
  },
  deployment: {
    chainId: 43113, activated: false, environment: 'anvil',
    deploymentId: 'anvil-fia-080-r3-adapter', rpcProfileId: 'fuji-fojasia-institutional',
    owner: signers.admin.address, registrar: await signers.registrar.getAddress(),
    organizations,
    roles: {
      requester: signers.requester.address, source: signers.source.address,
      receiver: signers.receiver.address, reviewer: signers.reviewer.address,
      verifier: signers.verifier.address,
    },
    historicalDocumentRegistry: { address: signers.verifier.address },
    contracts: Object.fromEntries(await Promise.all(names.map(async name => [name, {
      address: await deployed[name].getAddress(),
      codeHash: keccak256(await provider.getCode(await deployed[name].getAddress())),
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
  cases: { pending, confirmed },
};
writeFileSync(output, JSON.stringify(fixture, null, 2));
console.log('FIXTURE_READY');

const stop = () => {
  provider.destroy();
  processAnvil.kill();
  process.exit(0);
};
process.on('SIGTERM', stop);
process.on('SIGINT', stop);
await new Promise(() => {});
