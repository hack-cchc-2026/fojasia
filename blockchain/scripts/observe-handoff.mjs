import { Interface, ZeroAddress } from 'ethers';
import { address, ensure, GatewayError, profile, validHash } from '../src/common.mjs';
import { Rpc } from '../src/rpc.mjs';

function contract(descriptor, name) {
  const entry = descriptor.contracts?.[name];
  ensure(Array.isArray(entry?.abi), 'ANVIL_CONTRACT_ABI_REQUIRED');
  return { address: address(entry.address), abi: new Interface(entry.abi) };
}

function decisionStatus(decision, timestamp, valid) {
  if (decision.reviewer === ZeroAddress) return 'pending';
  if (!decision.approved) return 'rejected';
  if (decision.expiresAt <= timestamp) return 'expired';
  return valid ? 'approved' : 'inactive';
}

export async function observeHandoff(descriptor, { caseId, handoffId, version }) {
  ensure(descriptor?.environment === 'anvil' && descriptor.chainId === 43113, 'ANVIL_DESCRIPTOR_REQUIRED');
  ensure([caseId, handoffId].every(id => typeof id === 'string' && id.startsWith('0x') && validHash(id.slice(2))),
    'INVALID_HANDOFF_REFERENCE');
  ensure(Number.isSafeInteger(version) && version > 0, 'INVALID_HANDOFF_VERSION');

  const config = profile({ activeProfile: 'local-anvil', profiles: {
    'local-anvil': { chainId: descriptor.chainId, rpcUrl: descriptor.rpcUrl, rpcTimeoutMs: 2000 },
  } });
  const url = new URL(config.url);
  ensure(url.protocol === 'http:' && url.hostname === '127.0.0.1' && url.port &&
    url.pathname === '/' && !url.search, 'ANVIL_LOOPBACK_REQUIRED');
  const cases = contract(descriptor, 'CaseRegistry');
  const handoffs = contract(descriptor, 'HandoffRegistry');
  const approvals = contract(descriptor, 'ApprovalRegistry');
  const rpc = new Rpc(config);
  await rpc.checkChain();
  const block = await rpc.call('eth_getBlockByNumber', ['latest', false]);
  ensure(/^0x[0-9a-f]+$/i.test(block?.number) && /^0x[0-9a-f]+$/i.test(block?.timestamp) &&
    /^0x[0-9a-f]{64}$/i.test(block?.hash), 'INVALID_BLOCK_RESPONSE');

  async function read(target, method, args = []) {
    const raw = await rpc.call('eth_call', [{
      to: target.address, data: target.abi.encodeFunctionData(method, args),
    }, block.number]);
    try { return target.abi.decodeFunctionResult(method, raw); }
    catch { throw new GatewayError('CONTRACT_RESPONSE_MISMATCH'); }
  }

  const [[linkedCases], [linkedHandoffs], [expediente], [handoff]] = await Promise.all([
    read(approvals, 'cases'), read(approvals, 'handoffs'),
    read(cases, 'getCase', [caseId]), read(handoffs, 'getHandoff', [handoffId]),
  ]);
  ensure(linkedCases === cases.address && linkedHandoffs === handoffs.address, 'REGISTRY_MISMATCH');
  ensure(expediente.openedBy !== ZeroAddress && handoff.deliveredBy !== ZeroAddress &&
    handoff.caseId === caseId && handoff.version === BigInt(version) &&
    handoff.source === expediente.source && handoff.recipient === expediente.recipient, 'HANDOFF_SCOPE_MISMATCH');

  const [decision, [valid]] = await Promise.all([
    read(approvals, 'decisions', [handoffId]), read(approvals, 'isApproved', [handoffId]),
  ]);
  return {
    environment: 'anvil', chainId: config.chainId, blockHash: block.hash,
    caseId, handoffId, version, caseRegistry: cases.address, approvalRegistry: approvals.address,
    source: handoff.source, recipient: handoff.recipient, acknowledged: handoff.acknowledgedBy !== ZeroAddress,
    status: decisionStatus(decision, BigInt(block.timestamp), valid), closedVersion: expediente.closedVersion.toString(),
  };
}
