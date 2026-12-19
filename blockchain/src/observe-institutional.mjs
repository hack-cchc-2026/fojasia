/**
 * Lecturas institucionales de solo lectura. No firma, no cambia activeProfile
 * y no consulta el DocumentRegistry histórico como origen institucional.
 */
import { parseArgs } from 'node:util';
import { pathToFileURL } from 'node:url';
import { Interface, keccak256, ZeroAddress, ZeroHash } from 'ethers';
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
const ROLE_INDEX = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };

function abiOf(name, deployment) {
  if (deployment.abis?.[name]) return new Interface(deployment.abis[name]);
  const published = jsonFile(new URL(`deployments/fuji-c-chain/fojasia-institutional/abi/${name}.json`, ROOT));
  return new Interface(published.abi ?? published);
}

async function codeHashOf(rpc, contractAddress, blockTag) {
  return keccak256(await rpc.call('eth_getCode', [contractAddress, blockTag]));
}

async function read(rpc, target, method, args = [], blockTag = 'latest') {
  const raw = await rpc.call('eth_call', [{
    to: target.address, data: target.abi.encodeFunctionData(method, args),
  }, blockTag]);
  try { return target.abi.decodeFunctionResult(method, raw); }
  catch { throw new GatewayError('CONTRACT_RESPONSE_MISMATCH'); }
}

function pending(label) {
  return { status: 'pending_registration', label, confirmed: false };
}

function unbound(label) {
  return { status: 'unbound', label, confirmed: false };
}

function sameAddress(left, right) {
  return address(left).toLowerCase() === address(right).toLowerCase();
}

function sameHex(left, right) {
  return String(left).toLowerCase() === String(right).toLowerCase();
}

function fixtureOptions(env = process.env) {
  if (!env.FOJASIA_OBSERVE_FIXTURE) return {};
  const fixture = jsonFile(env.FOJASIA_OBSERVE_FIXTURE);
  const config = profile(fixture.profiles, fixture.deployment.rpcProfileId, env);
  ensure(['127.0.0.1', '[::1]'].includes(new URL(config.url).hostname), 'ANVIL_LOOPBACK_REQUIRED');
  return { deployment: fixture.deployment, profiles: fixture.profiles, smoke: fixture.smoke ?? null };
}

export function decodeDecision(values) {
  return { reviewer: values[0], approved: values[1], expiresAt: values[2] };
}

export function decodeManifest(values) {
  return { version: values[0], handoffId: values[1], referenceId: values[2], digest: values[3] };
}

function validateIntegrity(deployment, observed) {
  ensure(observed.chainId === 43113 && deployment.chainId === 43113, 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.participants.admin, deployment.owner), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.documents.registrar, deployment.registrar), 'DEPLOYMENT_MISMATCH');
  for (const name of CONTRACTS) {
    ensure(observed.contracts[name].codeHash === deployment.contracts[name].codeHash, 'CONTRACT_CODE_MISMATCH');
    ensure(sameAddress(observed.contracts[name].address, deployment.contracts[name].address), 'DEPLOYMENT_MISMATCH');
  }
  ensure(sameAddress(observed.dependencies.caseParticipants, deployment.contracts.ParticipantRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.handoffParticipants, deployment.contracts.ParticipantRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.approvalCases, deployment.contracts.CaseRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.approvalHandoffs, deployment.contracts.HandoffRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.manifestDocuments, deployment.contracts.DocumentRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.manifestApprovals, deployment.contracts.ApprovalRegistry.address), 'DEPLOYMENT_MISMATCH');
  ensure(sameAddress(observed.dependencies.finalizer, deployment.contracts.ManifestRegistry.address), 'DEPLOYMENT_MISMATCH');
  for (const organization of Object.values(observed.participants.organizations)) {
    ensure(organization.registered, 'DEPLOYMENT_MISMATCH');
  }
  for (const role of Object.values(observed.participants.roles)) {
    ensure(role.enabled, 'DEPLOYMENT_MISMATCH');
  }
}

export async function observeInstitutional({ caseId, handoffId } = {}, env = process.env, options = {}) {
  const deployment = options.deployment ?? DEPLOYMENT;
  const profiles = options.profiles ?? PROFILES;
  const smoke = options.smoke === undefined ? SMOKE : options.smoke;
  ensure(profiles.activeProfile === 'fuji-c-chain', 'ACTIVE_PROFILE_CHANGED');
  ensure(deployment.chainId === 43113 && deployment.activated === false, 'INSTITUTIONAL_DESCRIPTOR_REQUIRED');
  const config = profile(profiles, deployment.rpcProfileId, env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  const rpc = new Rpc(config);
  await rpc.checkChain(43113);
  const latest = await rpc.call('eth_getBlockByNumber', ['latest', false]);
  const blockTag = latest.number;
  const readAt = (target, method, args = []) => read(rpc, target, method, args, blockTag);

  const loaded = {};
  for (const name of CONTRACTS) {
    const meta = deployment.contracts[name];
    const contractAddress = address(meta.address);
    const hash = await codeHashOf(rpc, contractAddress, blockTag);
    ensure(hash === meta.codeHash, 'CONTRACT_CODE_MISMATCH');
    loaded[name] = { address: contractAddress, abi: abiOf(name, deployment), meta };
  }

  const participants = loaded.ParticipantRegistry;
  const documents = loaded.DocumentRegistry;
  const cases = loaded.CaseRegistry;
  const handoffs = loaded.HandoffRegistry;
  const approvals = loaded.ApprovalRegistry;
  const manifests = loaded.ManifestRegistry;

  const [admin] = await readAt(participants, 'admin');
  const [documentVersion] = await readAt(documents, 'VERSION');
  const [registrar] = await readAt(documents, 'registrar');
  const [registrationCount] = await readAt(documents, 'registrationCount');
  const [participantsOfCases] = await readAt(cases, 'participants');
  const [finalizer] = await readAt(cases, 'finalizer');
  const [handoffParticipants] = await readAt(handoffs, 'participants');
  const [approvalCases] = await readAt(approvals, 'cases');
  const [approvalHandoffs] = await readAt(approvals, 'handoffs');
  const [manifestDocuments] = await readAt(manifests, 'documents');
  const [manifestApprovals] = await readAt(manifests, 'approvals');

  const organizations = {};
  for (const [name, id] of Object.entries(deployment.organizations)) {
    organizations[name] = {
      id, registered: Boolean((await readAt(participants, 'organizations', [id]))[0]),
    };
  }
  const roles = {};
  const roleOrg = {
    requester: deployment.organizations.requester,
    source: deployment.organizations.source,
    receiver: deployment.organizations.recipient,
    reviewer: deployment.organizations.recipient,
    verifier: deployment.organizations.recipient,
  };
  for (const [name, account] of Object.entries(deployment.roles)) {
    roles[name] = {
      account,
      organization: roleOrg[name],
      enabled: Boolean((await readAt(participants, 'hasRole', [roleOrg[name], account, ROLE_INDEX[name]]))[0]),
    };
  }

  let smokeState = null;
  if (smoke?.evidence) {
    const smokeHash = (await readAt(documents, 'getHash', [smoke.evidence.referenceId, smoke.evidence.version]))[0];
    smokeState = {
      reference: smoke.evidence.reference, version: smoke.evidence.version,
      sha256: smoke.evidence.sha256, digest: smokeHash,
      txHash: smoke.txHash, blockNumber: smoke.receipt.blockNumber,
      confirmed: smokeHash === '0x' + smoke.evidence.sha256,
      verification: smokeHash === '0x' + smoke.evidence.sha256 ? 'match' : 'mismatch',
      purpose: 'infrastructure',
    };
  }

  const bound = Boolean(caseId);
  let caseState = bound ? pending('Caso institucional') : unbound('Caso institucional');
  let handoffState = bound ? pending('Transferencia documental') : unbound('Transferencia documental');
  let approvalState = bound ? pending('Decisión de revisión') : unbound('Decisión de revisión');
  let manifestState = bound ? pending('Manifiesto de cierre') : unbound('Manifiesto de cierre');
  let documentState = bound ? pending('Evidencia documental') : unbound('Evidencia documental');

  if (caseId) {
    const item = (await readAt(cases, 'getCase', [caseId]))[0];
    caseState = item.openedBy === ZeroAddress
      ? pending('Caso institucional')
      : {
        status: item.closedVersion === 0n ? 'open' : 'closed',
        confirmed: true, requester: item.requester, source: item.source, recipient: item.recipient,
        openedBy: item.openedBy, closedVersion: item.closedVersion.toString(),
      };
  }
  if (handoffId) {
    const item = (await readAt(handoffs, 'getHandoff', [handoffId]))[0];
    handoffState = item.deliveredBy === ZeroAddress
      ? pending('Transferencia documental')
      : {
        status: item.acknowledgedBy === ZeroAddress ? 'delivered' : 'acknowledged',
        confirmed: true, caseId: item.caseId, version: item.version.toString(),
        source: item.source, recipient: item.recipient,
        documentReference: item.documentReference, documentDigest: item.documentDigest,
        deliveredBy: item.deliveredBy, acknowledgedBy: item.acknowledgedBy,
      };
    const decision = decodeDecision(await readAt(approvals, 'decisions', [handoffId]));
    const approved = (await readAt(approvals, 'isApproved', [handoffId]))[0];
    const now = BigInt(latest.timestamp);
    approvalState = decision.reviewer === ZeroAddress
      ? pending('Decisión de revisión')
      : {
        status: !decision.approved ? 'rejected'
          : approved ? 'approved'
            : BigInt(decision.expiresAt) <= now ? 'expired' : 'inactive',
        confirmed: true, reviewer: decision.reviewer, approved: decision.approved,
        expiresAt: decision.expiresAt.toString(),
      };
    if (handoffState.confirmed) {
      const digest = (await readAt(documents, 'getHash', [handoffState.documentReference, Number(handoffState.version)]))[0];
      documentState = digest === ZeroHash
        ? pending('Evidencia documental')
        : {
          status: digest === handoffState.documentDigest ? 'confirmed' : 'mismatch',
          confirmed: digest === handoffState.documentDigest,
          version: handoffState.version, digest,
        };
    }
  }
  if (caseId) {
    const item = decodeManifest(await readAt(manifests, 'manifests', [caseId]));
    manifestState = item.digest === ZeroHash
      ? pending('Manifiesto de cierre')
      : {
        status: 'closed', confirmed: true, version: item.version.toString(),
        handoffId: item.handoffId, referenceId: item.referenceId, digest: item.digest,
      };
  }

  if (handoffState.confirmed && caseId) {
    ensure(sameHex(handoffState.caseId, caseId), 'BINDING_MISMATCH');
  }
  if (caseState.confirmed && handoffState.confirmed) {
    ensure(sameHex(handoffState.source, caseState.source) && sameHex(handoffState.recipient, caseState.recipient), 'BINDING_MISMATCH');
  }
  if (manifestState.confirmed && handoffId) {
    ensure(sameHex(manifestState.handoffId, handoffId), 'BINDING_MISMATCH');
    ensure(manifestState.version === caseState.closedVersion, 'BINDING_MISMATCH');
  }

  const snapshot = {
    schemaVersion: '1.0.0',
    mode: 'read-only',
    source: 'on-chain',
    status: 'observed',
    chainId: 43113,
    environment: deployment.environment,
    deploymentId: deployment.deploymentId,
    rpcProfileId: deployment.rpcProfileId,
    deploymentKind: 'institutional',
    activeProfile: profiles.activeProfile,
    observedAt: new Date().toISOString(),
    blockNumber: Number(BigInt(latest.number)),
    blockHash: latest.hash,
    observationScope: 'single-block',
    freshness: 'current',
    binding: bound ? 'bound' : 'unbound',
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
      expediente: documentState,
      smoke: smokeState,
    },
    case: caseState,
    handoff: handoffState,
    approval: approvalState,
    manifest: manifestState,
    historicalDocumentRegistry: deployment.historicalDocumentRegistry.address,
    integrity: 'matched',
  };
  validateIntegrity(deployment, snapshot);
  if (smokeState && !smokeState.confirmed) throw new GatewayError('SMOKE_MISMATCH');
  const confirmedBlock = await rpc.call('eth_getBlockByNumber', [blockTag, false]);
  ensure(confirmedBlock?.hash === latest.hash, 'OBSERVATION_BLOCK_CHANGED');
  return snapshot;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const { values } = parseArgs({
    options: { 'case-id': { type: 'string' }, 'handoff-id': { type: 'string' } },
  });
  observeInstitutional(
    { caseId: values['case-id'], handoffId: values['handoff-id'] },
    process.env,
    fixtureOptions(),
  ).then(result => {
    console.log(JSON.stringify(result, null, 2));
  }).catch(error => {
    console.error(JSON.stringify({ status: 'not_verifiable', code: error.code || 'READ_FAILED' }));
    process.exitCode = 1;
  });
}
