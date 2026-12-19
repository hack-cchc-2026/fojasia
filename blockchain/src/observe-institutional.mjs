/**
 * Lecturas institucionales de solo lectura. No firma, no cambia activeProfile
 * y no consulta el DocumentRegistry histórico como origen institucional.
 */
import { Interface, keccak256, ZeroAddress } from 'ethers';
import { address, ensure, GatewayError, jsonFile, profile } from './common.mjs';
import { Rpc } from './rpc.mjs';

const ROOT = new URL('../', import.meta.url);
const DEPLOYMENT = jsonFile(new URL('deployments/fuji-c-chain/fojasia-institutional/deployment.json', ROOT));
const PROFILES = jsonFile(new URL('config/profiles.json', ROOT));
const SMOKE = jsonFile(new URL('deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json', ROOT));
const CONTRACTS = [
  'ParticipantRegistry', 'HandoffRegistry', 'DocumentRegistry',
  'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry',
];

function abiOf(name) {
  const published = jsonFile(new URL(`deployments/fuji-c-chain/fojasia-institutional/abi/${name}.json`, ROOT));
  return new Interface(published.abi ?? published);
}

async function codeHashOf(rpc, contractAddress) {
  return keccak256(await rpc.call('eth_getCode', [contractAddress, 'latest']));
}

async function read(rpc, target, method, args = []) {
  const raw = await rpc.call('eth_call', [{
    to: target.address, data: target.abi.encodeFunctionData(method, args),
  }, 'latest']);
  try { return target.abi.decodeFunctionResult(method, raw); }
  catch { throw new GatewayError('CONTRACT_RESPONSE_MISMATCH'); }
}

function pending(label) {
  return { status: 'pending_registration', label, confirmed: false };
}

export async function observeInstitutional({ caseId, handoffId } = {}, env = process.env) {
  ensure(PROFILES.activeProfile === 'fuji-c-chain', 'ACTIVE_PROFILE_CHANGED');
  ensure(DEPLOYMENT.chainId === 43113 && DEPLOYMENT.activated === false, 'INSTITUTIONAL_DESCRIPTOR_REQUIRED');
  const config = profile(PROFILES, DEPLOYMENT.rpcProfileId, env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  const rpc = new Rpc(config);
  await rpc.checkChain(43113);

  const loaded = {};
  for (const name of CONTRACTS) {
    const meta = DEPLOYMENT.contracts[name];
    const contractAddress = address(meta.address);
    const hash = await codeHashOf(rpc, contractAddress);
    ensure(hash === meta.codeHash, 'CONTRACT_CODE_MISMATCH');
    loaded[name] = { address: contractAddress, abi: abiOf(name), meta };
  }

  const participants = loaded.ParticipantRegistry;
  const documents = loaded.DocumentRegistry;
  const cases = loaded.CaseRegistry;
  const handoffs = loaded.HandoffRegistry;
  const approvals = loaded.ApprovalRegistry;
  const manifests = loaded.ManifestRegistry;

  const [admin] = await read(rpc, participants, 'admin');
  const [documentVersion] = await read(rpc, documents, 'VERSION');
  const [registrar] = await read(rpc, documents, 'registrar');
  const [registrationCount] = await read(rpc, documents, 'registrationCount');
  const [participantsOfCases] = await read(rpc, cases, 'participants');
  const [finalizer] = await read(rpc, cases, 'finalizer');
  const [handoffParticipants] = await read(rpc, handoffs, 'participants');
  const [approvalCases] = await read(rpc, approvals, 'cases');
  const [approvalHandoffs] = await read(rpc, approvals, 'handoffs');
  const [manifestDocuments] = await read(rpc, manifests, 'documents');
  const [manifestApprovals] = await read(rpc, manifests, 'approvals');
  const smokeHash = (await read(rpc, documents, 'getHash', [SMOKE.evidence.referenceId, SMOKE.evidence.version]))[0];

  const organizations = {};
  for (const [name, id] of Object.entries(DEPLOYMENT.organizations)) {
    organizations[name] = {
      id, registered: Boolean((await read(rpc, participants, 'organizations', [id]))[0]),
    };
  }
  const roles = {};
  const roleIndex = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
  const roleOrg = {
    requester: DEPLOYMENT.organizations.requester,
    source: DEPLOYMENT.organizations.source,
    receiver: DEPLOYMENT.organizations.recipient,
    reviewer: DEPLOYMENT.organizations.recipient,
    verifier: DEPLOYMENT.organizations.recipient,
  };
  for (const [name, account] of Object.entries(DEPLOYMENT.roles)) {
    roles[name] = {
      account,
      organization: roleOrg[name],
      enabled: Boolean((await read(rpc, participants, 'hasRole', [roleOrg[name], account, roleIndex[name]]))[0]),
    };
  }

  let caseState = pending('Caso institucional');
  let handoffState = pending('Transferencia documental');
  let approvalState = pending('Decisión de revisión');
  let manifestState = pending('Manifiesto de cierre');
  if (caseId) {
    const item = (await read(rpc, cases, 'getCase', [caseId]))[0];
    caseState = item.openedBy === ZeroAddress
      ? pending('Caso institucional')
      : {
        status: item.closedVersion === 0n ? 'open' : 'closed',
        confirmed: true, requester: item.requester, source: item.source, recipient: item.recipient,
        openedBy: item.openedBy, closedVersion: item.closedVersion.toString(),
      };
  }
  if (handoffId) {
    const item = (await read(rpc, handoffs, 'getHandoff', [handoffId]))[0];
    handoffState = item.deliveredBy === ZeroAddress
      ? pending('Transferencia documental')
      : {
        status: item.acknowledgedBy === ZeroAddress ? 'delivered' : 'acknowledged',
        confirmed: true, caseId: item.caseId, version: item.version.toString(),
        source: item.source, recipient: item.recipient,
        documentReference: item.documentReference, documentDigest: item.documentDigest,
        deliveredBy: item.deliveredBy, acknowledgedBy: item.acknowledgedBy,
      };
    const decision = (await read(rpc, approvals, 'decisions', [handoffId]))[0];
    const approved = (await read(rpc, approvals, 'isApproved', [handoffId]))[0];
    approvalState = decision.reviewer === ZeroAddress
      ? pending('Decisión de revisión')
      : {
        status: !decision.approved ? 'rejected' : approved ? 'approved' : 'inactive',
        confirmed: true, reviewer: decision.reviewer, approved: decision.approved,
        expiresAt: decision.expiresAt.toString(),
      };
  }
  if (caseId && caseState.confirmed && caseState.status === 'closed') {
    const item = (await read(rpc, manifests, 'manifests', [caseId]))[0];
    manifestState = item.digest === '0x' + '00'.repeat(32)
      ? pending('Manifiesto de cierre')
      : {
        status: 'closed', confirmed: true, version: item.version.toString(),
        handoffId: item.handoffId, referenceId: item.referenceId, digest: item.digest,
      };
  }

  return {
    schemaVersion: '1.0.0',
    mode: 'read-only',
    source: 'on-chain',
    chainId: 43113,
    environment: DEPLOYMENT.environment,
    deploymentId: DEPLOYMENT.deploymentId,
    rpcProfileId: DEPLOYMENT.rpcProfileId,
    deploymentKind: 'institutional',
    activeProfile: PROFILES.activeProfile,
    contracts: Object.fromEntries(CONTRACTS.map(name => [name, {
      address: loaded[name].address, codeHash: loaded[name].meta.codeHash,
      contractVersion: loaded[name].meta.contractVersion, abiVersion: loaded[name].meta.abiVersion,
    }])),
    dependencies: {
      caseParticipants: participantsOfCases,
      handoffParticipants,
      approvalCases,
      approvalHandoffs,
      manifestDocuments,
      manifestApprovals,
      finalizer,
    },
    participants: { admin, organizations, roles },
    documents: {
      version: documentVersion, registrar, registrationCount: registrationCount.toString(),
      smoke: {
        reference: SMOKE.evidence.reference, version: SMOKE.evidence.version,
        sha256: SMOKE.evidence.sha256, digest: smokeHash,
        txHash: SMOKE.txHash, blockNumber: SMOKE.receipt.blockNumber,
        confirmed: smokeHash === '0x' + SMOKE.evidence.sha256,
        verification: smokeHash === '0x' + SMOKE.evidence.sha256 ? 'match' : 'mismatch',
      },
    },
    case: caseState,
    handoff: handoffState,
    approval: approvalState,
    manifest: manifestState,
    historicalDocumentRegistry: DEPLOYMENT.historicalDocumentRegistry.address,
  };
}

if (import.meta.url === new URL(process.argv[1], 'file://').href) {
  observeInstitutional().then(result => {
    console.log(JSON.stringify(result, null, 2));
  }).catch(error => {
    console.error(JSON.stringify({ status: 'error', code: error.code || 'READ_FAILED' }));
    process.exitCode = 1;
  });
}
