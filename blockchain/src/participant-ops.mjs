/**
 * Intenciones y lecturas E2E institucionales. No firma, no transmite y no
 * cambia activeProfile. El navegador no elige RPC, contratos ni calldata.
 */
import { createHash } from 'node:crypto';
import { Interface, ZeroAddress, ZeroHash, keccak256, sha256, verifyMessage } from 'ethers';
import { address, ensure, GatewayError, jsonFile, profile } from './common.mjs';
import { Rpc } from './rpc.mjs';

const ROOT = new URL('../', import.meta.url);
const PLATFORM_PLAN = new URL('../../platform/runtime/e2e_execution_manifest.json', import.meta.url);
const DEPLOYMENT = jsonFile(new URL('deployments/fuji-c-chain/fojasia-institutional/deployment.json', ROOT));
const PROFILES = jsonFile(new URL('config/profiles.json', ROOT));
const SMOKE = jsonFile(new URL('deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json', ROOT));
const PLAN_HASH = '3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527';
const ROLE_INDEX = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const ROLE_ORG = {
  requester: 'requester', source: 'source', receiver: 'recipient',
  reviewer: 'recipient', verifier: 'recipient',
};
const CONTRACTS = [
  'ParticipantRegistry', 'HandoffRegistry', 'DocumentRegistry',
  'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry',
];
const WEI_PER_AVAX = 10n ** 18n;
const MAX_TX_FEE = WEI_PER_AVAX / 100n;
const MAX_AGGREGATE_FEE = (WEI_PER_AVAX * 11n) / 100n;

const SCENARIO = {
  rejection: {
    caseId: '0xd23db4b7f929ebb6a5ab2e484c76ba6821a78c57dffa0d4d967c1dbd9cd1d71b',
    handoffId: '0x3e35e6553fc3dcfd0b2692a01cd4e58cf5b31c0f267d70ad2c1650f62787775f',
    documentReference: '0xbda88dc87a3a2193cb6f27e8469fddd437614c191f8e72fee168e2b24c78bbc8',
    documentDigest: '0x28eb11067cdffae5b983d5067f204eec7d33fa3cd2e706a314b8729604ef0803',
  },
  approval: {
    caseId: '0xe9b350e320a3ce5d62a9171873b0b51049f4eb1cd7e83bb68c2f15c6e22eea89',
    handoffId: '0xb175e3e33d342d8204a09867838923355267a477566daff56ff069f4a4d4f42f',
    documentReference: '0x2bd9fe93b0c5c7c70856dfe3731c44a33b6d45043938fd0a41ec8e89cba9f569',
    documentDigest: '0x24a1d0334c65e2b11f1c2cbd25f73844bf62fa0f1fe1a60ddb04454b050d252f',
    manifestReference: '0xceefe1f21b2f59e8bab7efbe62982bd460995bd23a7dfed58d67a7a9be50b018',
  },
};

const OPERATIONS = {
  R1: { scenario: 'rejection', role: 'requester', contract: 'CaseRegistry', method: 'open', purpose: 'Abrir el caso de rechazo', dependsOn: [], event: 'CaseOpened', custody: 'participant' },
  R2: { scenario: 'rejection', role: 'source', contract: 'HandoffRegistry', method: 'deliver', purpose: 'Entregar el handoff de rechazo', dependsOn: ['R1'], event: 'Delivered', custody: 'participant' },
  R3: { scenario: 'rejection', role: 'receiver', contract: 'HandoffRegistry', method: 'acknowledge', purpose: 'Acusar el handoff de rechazo', dependsOn: ['R2'], event: 'Acknowledged', custody: 'participant' },
  R4: { scenario: 'rejection', role: 'reviewer', contract: 'ApprovalRegistry', method: 'decide', purpose: 'Rechazar el handoff', dependsOn: ['R3'], event: 'Decided', custody: 'participant' },
  A1: { scenario: 'approval', role: 'requester', contract: 'CaseRegistry', method: 'open', purpose: 'Abrir el caso de aprobación', dependsOn: ['R4'], event: 'CaseOpened', custody: 'participant' },
  A2: { scenario: 'approval', role: 'source', contract: 'HandoffRegistry', method: 'deliver', purpose: 'Entregar el handoff de aprobación', dependsOn: ['A1'], event: 'Delivered', custody: 'participant' },
  A3: { scenario: 'approval', role: 'receiver', contract: 'HandoffRegistry', method: 'acknowledge', purpose: 'Acusar el handoff de aprobación', dependsOn: ['A2'], event: 'Acknowledged', custody: 'participant' },
  A4: { scenario: 'approval', role: 'reviewer', contract: 'ApprovalRegistry', method: 'decide', purpose: 'Aprobar el handoff', dependsOn: ['A3'], event: 'Decided', custody: 'participant' },
  A5: { scenario: 'approval', role: 'registrar', contract: 'DocumentRegistry', method: 'register', purpose: 'Anclar el documento sintético', dependsOn: ['A4'], event: 'DocumentRegistered', custody: 'institutional' },
  A6: { scenario: 'approval', role: 'registrar', contract: 'DocumentRegistry', method: 'register', purpose: 'Anclar el manifiesto', dependsOn: ['A5'], event: 'DocumentRegistered', custody: 'institutional' },
  A7: { scenario: 'approval', role: 'reviewer', contract: 'ManifestRegistry', method: 'finalize', purpose: 'Cerrar el caso con el manifiesto', dependsOn: ['A5', 'A6'], event: 'ManifestClosed', custody: 'participant' },
};

function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

function planHashOf(plan) {
  return createHash('sha256').update(JSON.stringify(canonical(plan))).digest('hex');
}

function loadPlan() {
  const plan = jsonFile(PLATFORM_PLAN);
  ensure(planHashOf(plan) === PLAN_HASH, 'PLAN_HASH_MISMATCH');
  ensure(plan.chainId === 43113 && plan.activeProfile === 'fuji-c-chain', 'PLAN_HASH_MISMATCH');
  return plan;
}

function abiOf(name, deployment) {
  if (deployment.abis?.[name]) return new Interface(deployment.abis[name]);
  const published = jsonFile(new URL(`deployments/fuji-c-chain/fojasia-institutional/abi/${name}.json`, ROOT));
  return new Interface(published.abi ?? published);
}

function fixtureOptions(env = process.env) {
  if (!env.FOJASIA_OPS_FIXTURE) return {};
  const fixture = jsonFile(env.FOJASIA_OPS_FIXTURE);
  const config = profile(fixture.profiles, fixture.deployment.rpcProfileId, env);
  ensure(['127.0.0.1', '[::1]'].includes(new URL(config.url).hostname), 'ANVIL_LOOPBACK_REQUIRED');
  return { deployment: fixture.deployment, profiles: fixture.profiles, fixture: true };
}

function runtime(env = process.env) {
  const options = fixtureOptions(env);
  const deployment = options.deployment ?? DEPLOYMENT;
  const profiles = options.profiles ?? PROFILES;
  ensure(profiles.activeProfile === 'fuji-c-chain', 'ACTIVE_PROFILE_CHANGED');
  ensure(deployment.chainId === 43113, 'FUJI_ONLY');
  const config = profile(profiles, deployment.rpcProfileId ?? 'fuji-fojasia-institutional', env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  const loopback = ['127.0.0.1', '[::1]'].includes(new URL(config.url).hostname);
  return { deployment, profiles, config, rpc: new Rpc(config), loopback, fixture: Boolean(options.fixture) };
}

function sameAddress(left, right) {
  return address(left).toLowerCase() === address(right).toLowerCase();
}

function hex(value) {
  return String(value).toLowerCase();
}

async function read(rpc, target, method, args = [], blockTag = 'latest') {
  const raw = await rpc.call('eth_call', [{
    to: target.address, data: target.abi.encodeFunctionData(method, args),
  }, blockTag]);
  try { return target.abi.decodeFunctionResult(method, raw); }
  catch { throw new GatewayError('CONTRACT_RESPONSE_MISMATCH'); }
}

function loadedContracts(deployment) {
  const loaded = {};
  for (const name of CONTRACTS) {
    loaded[name] = {
      address: address(deployment.contracts[name].address),
      abi: abiOf(name, deployment),
    };
  }
  return loaded;
}

function expectedSender(deployment, role) {
  if (role === 'registrar') return address(deployment.registrar);
  return address(deployment.roles[role]);
}

async function latestBlock(rpc) {
  return rpc.call('eth_getBlockByNumber', ['latest', false]);
}

async function identify(account) {
  const { deployment, rpc } = runtime();
  await rpc.checkChain(43113);
  const wallet = address(account);
  if (sameAddress(wallet, deployment.owner)) {
    return { account: wallet, role: 'owner', enabled: false, writable: false, reason: 'OWNER_EXCLUDED' };
  }
  if (sameAddress(wallet, deployment.registrar)) {
    return { account: wallet, role: 'registrar', enabled: true, writable: false, reason: 'REGISTRAR_CUSTODY' };
  }
  const participants = {
    address: address(deployment.contracts.ParticipantRegistry.address),
    abi: abiOf('ParticipantRegistry', deployment),
  };
  for (const [role, index] of Object.entries(ROLE_INDEX)) {
    const organization = deployment.organizations[ROLE_ORG[role]];
    const enabled = Boolean((await read(rpc, participants, 'hasRole', [organization, wallet, index]))[0]);
    if (enabled && sameAddress(wallet, deployment.roles[role])) {
      return {
        account: wallet, role, enabled: true, writable: role !== 'verifier',
        reason: role === 'verifier' ? 'VERIFIER_READ_ONLY' : null,
      };
    }
  }
  return { account: wallet, role: null, enabled: false, writable: false, reason: 'WALLET_UNKNOWN' };
}

async function encodeOperation(operationId) {
  const plan = loadPlan();
  const spec = OPERATIONS[operationId];
  ensure(spec, 'UNKNOWN_OPERATION');
  const planned = plan.operations.find(item => item.id === operationId);
  ensure(planned, 'UNKNOWN_OPERATION');
  const { deployment, rpc } = runtime();
  await rpc.checkChain(43113);
  const contracts = loadedContracts(deployment);
  const target = contracts[spec.contract];
  const ids = SCENARIO[spec.scenario];
  const orgs = deployment.organizations;
  let args;
  let data;
  if (operationId === 'R1' || operationId === 'A1') {
    args = [ids.caseId, orgs.requester, orgs.source, orgs.recipient];
    data = target.abi.encodeFunctionData('open', args);
  } else if (operationId === 'R2' || operationId === 'A2') {
    args = [ids.handoffId, ids.caseId, 1, orgs.source, orgs.recipient, ids.documentReference, ids.documentDigest];
    data = target.abi.encodeFunctionData('deliver', args);
  } else if (operationId === 'R3' || operationId === 'A3') {
    args = [ids.handoffId];
    data = target.abi.encodeFunctionData('acknowledge', args);
  } else if (operationId === 'R4' || operationId === 'A4') {
    const block = await latestBlock(rpc);
    const expiresAt = BigInt(block.timestamp) + 86400n;
    args = [ids.handoffId, operationId === 'A4', expiresAt];
    data = target.abi.encodeFunctionData('decide', args);
  } else if (operationId === 'A5') {
    args = [ids.documentReference, 1, ids.documentDigest];
    data = target.abi.encodeFunctionData('register', args);
  } else if (operationId === 'A6') {
    const manifests = contracts.ManifestRegistry;
    const preimage = (await read(rpc, manifests, 'manifestBytes', [ids.handoffId, ids.manifestReference]))[0];
    const digest = sha256(preimage);
    args = [ids.manifestReference, 1, digest];
    data = target.abi.encodeFunctionData('register', args);
  } else if (operationId === 'A7') {
    args = [ids.caseId, 1, ids.handoffId, ids.manifestReference];
    data = target.abi.encodeFunctionData('finalize', args);
  }
  if (!runtime().fixture && planned.data) {
    ensure(hex(data) === hex(planned.data), 'CALLDATA_MISMATCH');
  }
  if (!runtime().fixture) {
    ensure(sameAddress(target.address, planned.to), 'DESTINATION_MISMATCH');
    ensure(sameAddress(expectedSender(deployment, spec.role), planned.from), 'SENDER_MISMATCH');
  }
  const code = await rpc.call('eth_getCode', [target.address, 'latest']);
  const codeHash = keccak256(code);
  const expectedHash = deployment.contracts[spec.contract].codeHash;
  ensure(expectedHash && codeHash.toLowerCase() === expectedHash.toLowerCase(), 'CONTRACT_CODE_MISMATCH');
  return {
    operationId, spec, planned, deployment, rpc, target, args, data, codeHash,
    from: expectedSender(deployment, spec.role),
    gasLimit: planned.gasLimit,
  };
}

async function feeQuote(rpc, from, to, data, gasLimit) {
  const gasPrice = BigInt(await rpc.call('eth_gasPrice'));
  let estimate = null;
  try {
    estimate = BigInt(await rpc.call('eth_estimateGas', [{ from, to, data, value: '0x0' }]));
  } catch {
    estimate = null;
  }
  const maxFee = BigInt(gasLimit) * gasPrice;
  return {
    gasPrice: gasPrice.toString(),
    estimate: estimate === null ? null : estimate.toString(),
    gasLimit,
    maxFeeWei: maxFee.toString(),
    withinBudget: maxFee <= MAX_TX_FEE,
  };
}

async function simulate(operationId, from) {
  const prepared = await encodeOperation(operationId);
  ensure(sameAddress(from, prepared.from), 'WRONG_SIGNER');
  const quote = await feeQuote(prepared.rpc, prepared.from, prepared.target.address, prepared.data, prepared.gasLimit);
  let callOk = false;
  let revertReason = null;
  try {
    await prepared.rpc.call('eth_call', [{
      from: prepared.from, to: prepared.target.address, data: prepared.data, value: '0x0',
    }, 'latest']);
    callOk = true;
  } catch (error) {
    revertReason = error.code || 'SIMULATION_REVERTED';
  }
  const nonceLatest = Number(BigInt(await prepared.rpc.call('eth_getTransactionCount', [prepared.from, 'latest'])));
  const noncePending = Number(BigInt(await prepared.rpc.call('eth_getTransactionCount', [prepared.from, 'pending'])));
  return {
    operationId,
    from: prepared.from,
    to: prepared.target.address,
    data: prepared.data,
    value: '0',
    chainId: 43113,
    nonce: noncePending,
    nonceLatest,
    noncePending,
    method: prepared.spec.method,
    contract: prepared.spec.contract,
    codeHash: prepared.codeHash,
    decoded: prepared.args.map(value => typeof value === 'bigint' ? value.toString() : value),
    simulation: callOk ? 'ok' : 'reverted',
    revertReason,
    fee: quote,
    planHash: PLAN_HASH,
  };
}

async function revalidateExact({ operationId, from, to, data, nonce, gasLimit, codeHash }) {
  const prepared = await encodeOperation(operationId);
  ensure(sameAddress(from, prepared.from), 'WRONG_SIGNER');
  ensure(sameAddress(to, prepared.target.address), 'DESTINATION_MISMATCH');
  if (codeHash) ensure(prepared.codeHash.toLowerCase() === String(codeHash).toLowerCase(), 'CONTRACT_CODE_MISMATCH');
  const quote = await feeQuote(prepared.rpc, prepared.from, prepared.target.address, data, gasLimit ?? prepared.gasLimit);
  let callOk = false;
  let revertReason = null;
  try {
    await prepared.rpc.call('eth_call', [{
      from: prepared.from, to: prepared.target.address, data, value: '0x0',
    }, 'latest']);
    callOk = true;
  } catch (error) {
    revertReason = error.code || 'SIMULATION_REVERTED';
  }
  const nonceLatest = Number(BigInt(await prepared.rpc.call('eth_getTransactionCount', [prepared.from, 'latest'])));
  const noncePending = Number(BigInt(await prepared.rpc.call('eth_getTransactionCount', [prepared.from, 'pending'])));
  if (operationId === 'R4' || operationId === 'A4') {
    const decoded = prepared.target.abi.decodeFunctionData('decide', data);
    const block = await latestBlock(prepared.rpc);
    ensure(BigInt(decoded[2]) > BigInt(block.timestamp), 'INTENT_EXPIRED');
  }
  return {
    operationId,
    from: prepared.from,
    to: prepared.target.address,
    data,
    value: '0',
    chainId: 43113,
    nonce: noncePending,
    nonceLatest,
    noncePending,
    method: prepared.spec.method,
    contract: prepared.spec.contract,
    codeHash: prepared.codeHash,
    decoded: prepared.args.map(value => typeof value === 'bigint' ? value.toString() : value),
    simulation: callOk ? 'ok' : 'reverted',
    revertReason,
    fee: quote,
    planHash: PLAN_HASH,
    expectedNonce: Number(nonce),
  };
}

function eventMatches(receipt, spec, contracts, ids, expected = {}) {
  const target = contracts[spec.contract];
  const topic = target.abi.getEvent(spec.event).topicHash;
  const matched = (receipt.logs || []).some(log => {
    if (!sameAddress(log.address, target.address) || log.topics?.[0] !== topic) return false;
    try {
      const parsed = target.abi.parseLog(log);
      if (spec.event === 'CaseOpened') {
        return hex(parsed.args.caseId) === hex(ids.caseId)
          && sameAddress(parsed.args.actor, expected.from)
          && hex(parsed.args.requester) === hex(expected.requester)
          && hex(parsed.args.source) === hex(expected.source)
          && hex(parsed.args.recipient) === hex(expected.recipient);
      }
      if (spec.event === 'Delivered') {
        return hex(parsed.args.handoffId) === hex(ids.handoffId)
          && hex(parsed.args.caseId) === hex(ids.caseId)
          && parsed.args.version === 1n
          && sameAddress(parsed.args.actor, expected.from);
      }
      if (spec.event === 'Acknowledged') {
        return hex(parsed.args.handoffId) === hex(ids.handoffId) && sameAddress(parsed.args.actor, expected.from);
      }
      if (spec.event === 'Decided') {
        return hex(parsed.args.handoffId) === hex(ids.handoffId)
          && sameAddress(parsed.args.reviewer, expected.from)
          && parsed.args.approved === Boolean(expected.approved)
          && parsed.args.expiresAt === BigInt(expected.expiresAt ?? parsed.args.expiresAt);
      }
      if (spec.event === 'DocumentRegistered') {
        return hex(parsed.args.referenceId) === hex(expected.referenceId)
          && parsed.args.version === 1n
          && hex(parsed.args.digest) === hex(expected.digest)
          && sameAddress(parsed.args.registrar, expected.from);
      }
      if (spec.event === 'ManifestClosed') {
        return hex(parsed.args.caseId) === hex(ids.caseId)
          && parsed.args.version === 1n
          && hex(parsed.args.handoffId) === hex(ids.handoffId)
          && hex(parsed.args.referenceId) === hex(ids.manifestReference)
          && hex(parsed.args.digest) === hex(expected.digest);
      }
      return false;
    } catch {
      return false;
    }
  });
  if (spec.event !== 'ManifestClosed') return matched;
  const closed = contracts.CaseRegistry;
  const closedTopic = closed.abi.getEvent('CaseClosed').topicHash;
  const caseClosed = (receipt.logs || []).some(log => {
    if (!sameAddress(log.address, closed.address) || log.topics?.[0] !== closedTopic) return false;
    try {
      const parsed = closed.abi.parseLog(log);
      return hex(parsed.args.caseId) === hex(ids.caseId) && parsed.args.version === 1n;
    } catch {
      return false;
    }
  });
  return matched && caseClosed;
}

async function resultingState(operationId, blockTag = 'latest') {
  const spec = OPERATIONS[operationId];
  const ids = SCENARIO[spec.scenario];
  const { deployment, rpc } = runtime();
  const contracts = loadedContracts(deployment);
  if (operationId.endsWith('1')) {
    const current = (await read(rpc, contracts.CaseRegistry, 'getCase', [ids.caseId], blockTag))[0];
    return { openedBy: current.openedBy, closedVersion: current.closedVersion.toString(), open: current.openedBy !== ZeroAddress };
  }
  if (operationId.endsWith('2') || operationId.endsWith('3')) {
    const current = (await read(rpc, contracts.HandoffRegistry, 'getHandoff', [ids.handoffId], blockTag))[0];
    return {
      deliveredBy: current.deliveredBy, acknowledgedBy: current.acknowledgedBy,
      delivered: current.deliveredBy !== ZeroAddress, acknowledged: current.acknowledgedBy !== ZeroAddress,
    };
  }
  if (operationId === 'R4' || operationId === 'A4') {
    const decision = await read(rpc, contracts.ApprovalRegistry, 'decisions', [ids.handoffId], blockTag);
    const approved = Boolean((await read(rpc, contracts.ApprovalRegistry, 'isApproved', [ids.handoffId], blockTag))[0]);
    return { reviewer: decision[0], approved: decision[1], expiresAt: decision[2].toString(), isApproved: approved };
  }
  if (operationId === 'A5') {
    const digest = (await read(rpc, contracts.DocumentRegistry, 'getHash', [ids.documentReference, 1], blockTag))[0];
    return { digest, registered: digest !== ZeroHash, referenceId: ids.documentReference, version: 1 };
  }
  if (operationId === 'A6') {
    const digest = (await read(rpc, contracts.DocumentRegistry, 'getHash', [ids.manifestReference, 1], blockTag))[0];
    return { digest, registered: digest !== ZeroHash, referenceId: ids.manifestReference, version: 1 };
  }
  if (operationId === 'A7') {
    const current = (await read(rpc, contracts.CaseRegistry, 'getCase', [ids.caseId], blockTag))[0];
    const manifest = await read(rpc, contracts.ManifestRegistry, 'manifests', [ids.caseId], blockTag);
    return {
      closedVersion: current.closedVersion.toString(), manifestVersion: manifest[0].toString(),
      handoffId: manifest[1], referenceId: manifest[2], digest: manifest[3],
    };
  }
  return {};
}

function stateConfirms(operationId, state) {
  if (operationId.endsWith('1')) return state.open === true;
  if (operationId.endsWith('2')) return state.delivered === true;
  if (operationId.endsWith('3')) return state.acknowledged === true;
  if (operationId === 'R4') return state.reviewer !== ZeroAddress && state.approved === false && state.isApproved === false;
  if (operationId === 'A4') return state.reviewer !== ZeroAddress && state.approved === true;
  if (operationId === 'A5' || operationId === 'A6') return state.registered === true;
  if (operationId === 'A7') return state.closedVersion === '1' && state.manifestVersion === '1';
  return false;
}

async function expectedEventArgs(operationId, prepared, data, blockTag = 'latest') {
  const ids = SCENARIO[prepared.spec.scenario];
  const deployment = prepared.deployment;
  if (operationId.endsWith('1')) {
    return {
      from: prepared.from, requester: deployment.organizations.requester,
      source: deployment.organizations.source, recipient: deployment.organizations.recipient,
    };
  }
  if (operationId === 'R4' || operationId === 'A4') {
    const decoded = prepared.target.abi.decodeFunctionData('decide', data);
    return { from: prepared.from, approved: Boolean(decoded[1]), expiresAt: decoded[2].toString() };
  }
  if (operationId === 'A5') {
    return { from: prepared.from, referenceId: ids.documentReference, digest: ids.documentDigest };
  }
  if (operationId === 'A6') {
    const decoded = prepared.target.abi.decodeFunctionData('register', data);
    return { from: prepared.from, referenceId: ids.manifestReference, digest: decoded[2] };
  }
  if (operationId === 'A7') {
    const manifests = loadedContracts(deployment).ManifestRegistry;
    const preimage = (await read(prepared.rpc, manifests, 'manifestBytes', [ids.handoffId, ids.manifestReference], blockTag))[0];
    return { from: prepared.from, digest: sha256(preimage) };
  }
  return { from: prepared.from };
}

function txType(tx) {
  if (tx.type === undefined || tx.type === null) return 0;
  return Number(BigInt(tx.type));
}

function feeParamsOk(tx, gasPrice) {
  const type = txType(tx);
  if (type === 0 || type === 1) {
    if (tx.gasPrice === undefined || tx.gasPrice === null) return false;
    if (gasPrice && BigInt(tx.gasPrice) > BigInt(gasPrice)) return false;
    return true;
  }
  if (type === 2) {
    if (tx.maxFeePerGas == null || tx.maxPriorityFeePerGas == null) return false;
    if (gasPrice && BigInt(tx.maxFeePerGas) > BigInt(gasPrice)) return false;
    return true;
  }
  return false;
}

async function reconcile({ operationId, txHash, from, nonce, to, data, gasLimit, gasPrice, maxFeeWei }) {
  const prepared = await encodeOperation(operationId);
  const { rpc, deployment } = runtime();
  await rpc.checkChain(43113);
  ensure(typeof txHash === 'string' && /^0x[0-9a-fA-F]{64}$/.test(txHash), 'INVALID_TX_HASH');
  const tx = await rpc.call('eth_getTransactionByHash', [txHash]);
  if (!tx) return { status: 'UNCERTAIN', reason: 'TX_NOT_FOUND' };
  const receipt = await rpc.call('eth_getTransactionReceipt', [txHash]);
  if (!receipt) return { status: 'PENDING', txHash, nonce: Number(BigInt(tx.nonce)) };
  const hashOk = hex(tx.hash) === hex(txHash) && hex(receipt.transactionHash) === hex(txHash);
  const blockPairOk = hex(tx.blockHash) === hex(receipt.blockHash)
    && Number(BigInt(tx.blockNumber)) === Number(BigInt(receipt.blockNumber));
  const chainOk = tx.chainId === undefined || Number(BigInt(tx.chainId)) === 43113;
  const senderOk = sameAddress(tx.from, from) && sameAddress(tx.from, prepared.from);
  const destOk = sameAddress(tx.to, to) && sameAddress(tx.to, prepared.target.address);
  const dataOk = hex(tx.input) === hex(data);
  const nonceOk = Number(BigInt(tx.nonce)) === Number(nonce);
  const valueOk = BigInt(tx.value) === 0n;
  if (!hashOk || !blockPairOk || !chainOk || !senderOk || !destOk || !dataOk || !nonceOk || !valueOk) {
    return { status: 'UNCERTAIN', reason: 'TX_MISMATCH', txHash, mined: true };
  }
  const block = await rpc.call('eth_getBlockByNumber', [receipt.blockNumber, false]);
  if (!block || hex(block.hash) !== hex(receipt.blockHash) || Number(BigInt(block.number)) !== Number(BigInt(receipt.blockNumber))) {
    return { status: 'NOT_VERIFIABLE', reason: 'NON_CANONICAL_BLOCK', txHash, blockNumber: Number(BigInt(receipt.blockNumber)), blockHash: receipt.blockHash };
  }
  const authorizedGas = BigInt(gasLimit ?? prepared.gasLimit);
  const gasUsedOk = BigInt(receipt.gasUsed) <= authorizedGas;
  const gasOk = prepared.spec.custody === 'institutional'
    ? gasUsedOk
    : gasUsedOk && BigInt(tx.gas) <= authorizedGas;
  const paramsOk = feeParamsOk(tx, gasPrice);
  const fee = (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice ?? tx.gasPrice ?? tx.maxFeePerGas ?? 0)).toString();
  const budgetOk = (!maxFeeWei || BigInt(fee) <= BigInt(maxFeeWei)) && BigInt(fee) <= MAX_TX_FEE;
  const contracts = loadedContracts(deployment);
  const ids = SCENARIO[prepared.spec.scenario];
  const blockTag = receipt.blockNumber;
  const expected = await expectedEventArgs(operationId, prepared, data, blockTag);
  const eventOk = eventMatches(receipt, prepared.spec, contracts, ids, expected);
  const state = await resultingState(operationId, blockTag);
  const code = await rpc.call('eth_getCode', [prepared.target.address, blockTag]);
  const codeOk = keccak256(code).toLowerCase() === prepared.codeHash.toLowerCase();
  const blockAfter = await rpc.call('eth_getBlockByNumber', [receipt.blockNumber, false]);
  if (!blockAfter || hex(blockAfter.hash) !== hex(receipt.blockHash)) {
    return {
      status: 'NOT_VERIFIABLE', reason: 'NON_CANONICAL_BLOCK', txHash,
      blockNumber: Number(BigInt(receipt.blockNumber)), blockHash: receipt.blockHash, feeWei: fee,
    };
  }
  let digestOk = true;
  if (operationId === 'A5') digestOk = hex(state.digest) === hex(ids.documentDigest);
  if (operationId === 'A6') digestOk = hex(state.digest) === hex(expected.digest);
  if (operationId === 'A7') {
    digestOk = hex(state.handoffId) === hex(ids.handoffId)
      && hex(state.referenceId) === hex(ids.manifestReference)
      && hex(state.digest) === hex(expected.digest);
  }
  const paramViolation = !gasOk || !paramsOk || !budgetOk;
  const confirmed = Number(receipt.status) === 1 && eventOk && digestOk && codeOk && stateConfirms(operationId, state) && !paramViolation;
  let status = Number(receipt.status) === 1 ? (confirmed ? 'CONFIRMED' : 'UNCERTAIN') : 'REVERTED';
  let reason = confirmed ? null : (Number(receipt.status) === 1 ? 'STATE_OR_EVENT_MISMATCH' : 'RECEIPT_REVERTED');
  if (paramViolation) {
    status = Number(receipt.status) === 1 ? 'UNCERTAIN' : 'REVERTED';
    reason = 'PARAM_OR_BUDGET_VIOLATION';
  }
  return {
    status,
    txHash,
    from: tx.from,
    to: tx.to,
    nonce: Number(BigInt(tx.nonce)),
    chainId: 43113,
    blockNumber: Number(BigInt(receipt.blockNumber)),
    blockHash: receipt.blockHash,
    receiptStatus: Number(receipt.status),
    event: prepared.spec.event,
    eventConfirmed: eventOk,
    state,
    feeWei: fee,
    gasUsed: receipt.gasUsed,
    gas: tx.gas,
    txType: txType(tx),
    gasPrice: tx.gasPrice ?? null,
    maxFeePerGas: tx.maxFeePerGas ?? null,
    maxPriorityFeePerGas: tx.maxPriorityFeePerGas ?? null,
    effectiveGasPrice: receipt.effectiveGasPrice ?? tx.gasPrice,
    paramViolation,
    gasOk,
    paramsOk,
    budgetOk,
    authorizedGas: authorizedGas.toString(),
    authorizedGasPrice: gasPrice ?? null,
    authorizedMaxFeeWei: maxFeeWei ?? null,
    reason,
  };
}

async function observe() {
  const { deployment, rpc, fixture } = runtime();
  await rpc.checkChain(43113);
  const contracts = loadedContracts(deployment);
  const block = await latestBlock(rpc);
  const rejection = {};
  const approval = {};
  for (const [label, ids] of Object.entries(SCENARIO)) {
    const current = (await read(rpc, contracts.CaseRegistry, 'getCase', [ids.caseId]))[0];
    const handoff = (await read(rpc, contracts.HandoffRegistry, 'getHandoff', [ids.handoffId]))[0];
    const decision = await read(rpc, contracts.ApprovalRegistry, 'decisions', [ids.handoffId]);
    const approved = Boolean((await read(rpc, contracts.ApprovalRegistry, 'isApproved', [ids.handoffId]))[0]);
    const manifest = await read(rpc, contracts.ManifestRegistry, 'manifests', [ids.caseId]);
    const snapshot = {
      caseOpen: current.openedBy !== ZeroAddress,
      openedBy: current.openedBy,
      closedVersion: current.closedVersion.toString(),
      delivered: handoff.deliveredBy !== ZeroAddress,
      acknowledged: handoff.acknowledgedBy !== ZeroAddress,
      reviewer: decision[0],
      approved: decision[1],
      isApproved: approved,
      manifestPresent: manifest[0] !== 0n,
    };
    if (label === 'rejection') Object.assign(rejection, snapshot);
    else Object.assign(approval, snapshot);
  }
  const institutionalCount = (await read(rpc, contracts.DocumentRegistry, 'registrationCount'))[0].toString();
  let historicalCount = null;
  let smokeMatch = null;
  if (!fixture) {
    const historical = {
      address: address(deployment.historicalDocumentRegistry.address),
      abi: abiOf('DocumentRegistry', deployment),
    };
    historicalCount = (await read(rpc, historical, 'registrationCount'))[0].toString();
    const smokeHash = (await read(rpc, contracts.DocumentRegistry, 'getHash', [SMOKE.evidence.referenceId, SMOKE.evidence.version]))[0];
    smokeMatch = smokeHash === '0x' + SMOKE.evidence.sha256;
  }
  return {
    chainId: 43113,
    blockNumber: Number(BigInt(block.number)),
    planHash: PLAN_HASH,
    rejection,
    approval,
    institutionalRegistrationCount: institutionalCount,
    historicalRegistrationCount: historicalCount,
    smokeMatch,
    activeProfile: 'fuji-c-chain',
  };
}

async function catalog() {
  const plan = loadPlan();
  const { deployment, loopback, fixture } = runtime();
  return {
    planHash: PLAN_HASH,
    chainId: 43113,
    network: 'Avalanche Fuji C-Chain',
    activeProfile: 'fuji-c-chain',
    fujiWritesEnabled: false,
    loopback,
    fixture,
    limits: plan.limits,
    ownerExcluded: true,
    verifierReadOnly: true,
    registrarCustody: 'institutional',
    contracts: Object.fromEntries(CONTRACTS.map(name => [name, deployment.contracts[name].address])),
    roles: { ...deployment.roles, registrar: deployment.registrar },
    organizations: deployment.organizations,
    operations: Object.entries(OPERATIONS).map(([id, spec]) => ({
      id, ...spec, contractAddress: deployment.contracts[spec.contract].address,
      expectedSigner: expectedSender(deployment, spec.role),
      gasLimit: plan.operations.find(item => item.id === id).gasLimit,
    })),
  };
}

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  const text = Buffer.concat(chunks).toString('utf8').trim();
  return text ? JSON.parse(text) : {};
}

const commands = {
  catalog,
  identify: input => identify(input.account),
  prepare: input => encodeOperation(input.operationId).then(async prepared => {
    const quote = await feeQuote(prepared.rpc, prepared.from, prepared.target.address, prepared.data, prepared.gasLimit);
    return {
      operationId: prepared.operationId,
      from: prepared.from,
      to: prepared.target.address,
      data: prepared.data,
      value: '0',
      chainId: 43113,
      method: prepared.spec.method,
      contract: prepared.spec.contract,
      decoded: prepared.args.map(value => typeof value === 'bigint' ? value.toString() : value),
      gasLimit: prepared.gasLimit,
      gasPrice: quote.gasPrice,
      maxFeeWei: quote.maxFeeWei,
      estimate: quote.estimate,
      planHash: PLAN_HASH,
      custody: prepared.spec.custody,
    };
  }),
  simulate: input => simulate(input.operationId, input.from),
  revalidate: input => revalidateExact(input),
  'verify-message': input => {
    try {
      return { account: verifyMessage(input.message, input.signature) };
    } catch {
      throw new GatewayError('WALLET_CONTROL_UNPROVEN');
    }
  },
  'manifest-digest': async () => {
    const { deployment, rpc } = runtime();
    const manifests = loadedContracts(deployment).ManifestRegistry;
    const ids = SCENARIO.approval;
    const preimage = (await read(rpc, manifests, 'manifestBytes', [ids.handoffId, ids.manifestReference]))[0];
    return { digest: sha256(preimage).slice(2), preimage };
  },
  tx: async input => {
    const { rpc } = runtime();
    await rpc.checkChain(43113);
    const tx = await rpc.call('eth_getTransactionByHash', [input.txHash]);
    ensure(tx, 'TX_NOT_FOUND');
    return {
      from: tx.from, nonce: Number(BigInt(tx.nonce)), to: tx.to, data: tx.input, chainId: 43113,
      value: tx.value, hash: tx.hash, blockNumber: tx.blockNumber, blockHash: tx.blockHash,
    };
  },
  nonce: async input => {
    const { rpc } = runtime();
    await rpc.checkChain(43113);
    const latest = Number(BigInt(await rpc.call('eth_getTransactionCount', [address(input.account), 'latest'])));
    const pending = Number(BigInt(await rpc.call('eth_getTransactionCount', [address(input.account), 'pending'])));
    return { nonce: pending, nonceLatest: latest, noncePending: pending };
  },
  reconcile,
  observe,
  'finalize-denial': async () => {
    const { deployment, rpc } = runtime();
    const contracts = loadedContracts(deployment);
    const ids = SCENARIO.rejection;
    const data = contracts.ManifestRegistry.abi.encodeFunctionData('finalize', [
      ids.caseId, 1, ids.handoffId, SCENARIO.approval.manifestReference,
    ]);
    try {
      await rpc.call('eth_call', [{
        from: expectedSender(deployment, 'reviewer'),
        to: contracts.ManifestRegistry.address,
        data, value: '0x0',
      }, 'latest']);
      return { denied: false };
    } catch {
      return { denied: true };
    }
  },
};

const command = process.argv[2];
ensure(commands[command], 'UNKNOWN_COMMAND');
try {
  const result = await commands[command](await readStdin());
  process.stdout.write(JSON.stringify(result) + '\n');
} catch (error) {
  const code = error instanceof GatewayError ? error.code : 'OPS_UNAVAILABLE';
  process.stdout.write(JSON.stringify({ error: code }) + '\n');
  process.exitCode = 2;
}
