/**
 * Estimación Anvil de las 11 escrituras E2E. No firma ni transmite en Fuji.
 */
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { setTimeout as delay } from 'node:timers/promises';
import { ContractFactory, JsonRpcProvider, keccak256, sha256, toUtf8Bytes } from 'ethers';
import { compileFlow } from './build-flow.mjs';
import { artifact, jsonFile, referenceId } from '../src/common.mjs';

const deployment = jsonFile(new URL('../deployments/fuji-c-chain/fojasia-institutional/deployment.json', import.meta.url));
const Role = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const compiled = compileFlow();
const socket = createServer();
await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
const port = socket.address().port;
await new Promise((resolve, reject) => socket.close(error => error ? reject(error) : resolve()));
const rpcUrl = `http://127.0.0.1:${port}`;
const anvil = spawn(process.execPath, [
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
  if (ready || anvil.exitCode !== null) break;
  await delay(100);
}
if (!ready) {
  anvil.kill();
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
async function mined(tx) {
  const receipt = await (await tx).wait();
  if (receipt.status !== 1) throw new Error('setup failed');
  return receipt;
}
function limit(estimate) {
  return (estimate * 12n / 10n).toString();
}

const participants = await deploy('ParticipantRegistry', signers.admin.address);
for (const id of Object.values(deployment.organizations)) await mined(participants.addOrganization(id));
for (const [role, organization] of Object.entries({
  requester: deployment.organizations.requester, source: deployment.organizations.source,
  receiver: deployment.organizations.recipient, reviewer: deployment.organizations.recipient,
  verifier: deployment.organizations.recipient,
})) {
  await mined(participants.setRole(organization, signers[role].address, Role[role], true));
}
const handoffs = await deploy('HandoffRegistry', participants);
const cases = await deploy('CaseRegistry', participants);
const approvals = await deploy('ApprovalRegistry', cases, handoffs);
const documents = await deploy('DocumentRegistry', await signers.registrar.getAddress());
const manifests = await deploy('ManifestRegistry', documents, approvals);
await mined(cases.setFinalizer(manifests));

const rejection = {
  caseId: keccak256(toUtf8Bytes('e2e-rejection-fj-0001-v1/case')),
  handoffId: keccak256(toUtf8Bytes('e2e-rejection-fj-0001-v1/handoff')),
};
const approval = {
  caseId: keccak256(toUtf8Bytes('e2e-approval-fj-0001-v1/case')),
  handoffId: keccak256(toUtf8Bytes('e2e-approval-fj-0001-v1/handoff')),
};
const documentEvidence = {
  kind: 'document_version',
  reference: 'ev-c383b305afe0d37d10d3f9b7abdc6300',
  version: 1,
  sha256: sha256(toUtf8Bytes('FIA-080-R3 / documento sintetico E2E institucional / no reutilizar smoke')).slice(2),
  synthetic: true,
};
const documentReference = referenceId(documentEvidence);
const manifestReference = referenceId({
  kind: 'manifest', reference: 'ev-c1b28912e337fb889e04c684b6fc966a', version: 1,
  sha256: '00'.repeat(32), synthetic: true,
});
const expiresAt = BigInt((await provider.getBlock('latest')).timestamp) + 86400n;
const digest = '0x' + documentEvidence.sha256;

async function estimate(label, contract, signer, method, args) {
  const populated = await contract.connect(signer)[method].populateTransaction(...args);
  const estimateGas = await signer.estimateGas({ ...populated, from: signer.address });
  await mined(signer.sendTransaction(populated));
  return { label, method, estimateGas: estimateGas.toString(), gasLimit: limit(estimateGas) };
}

const estimates = [];
estimates.push(await estimate('R1', cases, signers.requester, 'open', [
  rejection.caseId, deployment.organizations.requester, deployment.organizations.source, deployment.organizations.recipient,
]));
estimates.push(await estimate('R2', handoffs, signers.source, 'deliver', [
  rejection.handoffId, rejection.caseId, 1, deployment.organizations.source, deployment.organizations.recipient,
  documentReference, digest,
]));
estimates.push(await estimate('R3', handoffs, signers.receiver, 'acknowledge', [rejection.handoffId]));
estimates.push(await estimate('R4', approvals, signers.reviewer, 'decide', [rejection.handoffId, false, expiresAt]));

estimates.push(await estimate('A1', cases, signers.requester, 'open', [
  approval.caseId, deployment.organizations.requester, deployment.organizations.source, deployment.organizations.recipient,
]));
estimates.push(await estimate('A2', handoffs, signers.source, 'deliver', [
  approval.handoffId, approval.caseId, 1, deployment.organizations.source, deployment.organizations.recipient,
  documentReference, digest,
]));
estimates.push(await estimate('A3', handoffs, signers.receiver, 'acknowledge', [approval.handoffId]));
estimates.push(await estimate('A4', approvals, signers.reviewer, 'decide', [approval.handoffId, true, expiresAt]));
estimates.push(await estimate('A5', documents, signers.registrar, 'register', [documentReference, 1, digest]));
const preimage = await manifests.manifestBytes(approval.handoffId, manifestReference);
const manifestDigest = sha256(preimage);
estimates.push(await estimate('A6', documents, signers.registrar, 'register', [manifestReference, 1, manifestDigest]));
estimates.push(await estimate('A7', manifests, signers.reviewer, 'finalize', [
  approval.caseId, 1, approval.handoffId, manifestReference,
]));

console.log(JSON.stringify({
  mode: 'anvil-estimate-only', fujiWrites: false, expiresAt: expiresAt.toString(),
  manifestPreimage: preimage, manifestDigest, estimates,
}, null, 2));

provider.destroy();
anvil.kill();
