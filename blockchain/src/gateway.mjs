import { readFileSync, statSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { Wallet, keccak256, getCreateAddress, parseEther } from 'ethers';
import {
  artifact, abi, codeHash, ensure, GatewayError, address, profile,
  validateRequest, validateEvidence, validHash, fingerprint, referenceId, registerData,
} from './common.mjs';
import { Rpc } from './rpc.mjs';

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const hexHash = value => typeof value === 'string' && /^0x[0-9a-f]{64}$/i.test(value);
const replayFingerprint = request => fingerprint({
  scope: request.scope, idempotencyKey: request.idempotencyKey,
  sourceEventId: request.sourceEventId, evidence: request.evidence,
});

function secretFile(path, maxBytes) {
  ensure(typeof path === 'string' && path.length > 0, 'SIGNER_NOT_CONFIGURED');
  try {
    const stat = statSync(path);
    ensure(stat.isFile() && (stat.mode & 0o077) === 0 && stat.size <= maxBytes, 'INSECURE_SECRET_FILE');
    return readFileSync(path, 'utf8');
  } catch (error) {
    if (error instanceof GatewayError) throw error;
    throw new GatewayError('SECRET_FILE_UNAVAILABLE');
  }
}

async function unlock(env) {
  const encrypted = secretFile(env.FOJASIA_KEYSTORE, 2 * 1024 * 1024);
  const password = secretFile(env.FOJASIA_PASSWORD_FILE, 65536).replace(/\r?\n$/, '');
  try { return await Wallet.fromEncryptedJson(encrypted, password); }
  catch { throw new GatewayError('SIGNER_UNLOCK_FAILED'); }
}

function validateDestination(destination) {
  ensure(destination && Number.isSafeInteger(destination.chainId) && destination.chainId > 0, 'ORIGIN_UNKNOWN');
  ensure(typeof destination.deploymentId === 'string' && destination.deploymentId.length > 0, 'ORIGIN_UNKNOWN');
  ensure(destination.contractVersion === artifact.contractVersion && destination.abiVersion === '1.0.0', 'CONTRACT_VERSION_MISMATCH');
  ensure(destination.codeHash === codeHash, 'CONTRACT_CODE_MISMATCH');
  address(destination.contractAddress);
  ensure(typeof destination.rpcProfileId === 'string', 'ORIGIN_UNKNOWN');
  return destination;
}

function origin(catalog, destination, env) {
  validateDestination(destination);
  const config = profile(catalog, destination.rpcProfileId, env);
  ensure(config.chainId === destination.chainId, 'ORIGIN_PROFILE_MISMATCH');
  return new Rpc(config);
}

export async function check(catalog, { deployment, signer, env = process.env } = {}) {
  const config = profile(catalog, undefined, env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  const rpc = new Rpc(config);
  await rpc.checkChain(43113);
  const result = {
    status: 'ok', chainId: 43113, profileId: config.id, checkedAt: new Date().toISOString(),
    latestBlockNumber: Number(BigInt(await rpc.call('eth_blockNumber'))),
  };
  if (deployment) {
    validateDestination(deployment.destination);
    ensure(deployment.destination.chainId === 43113, 'FUJI_ONLY');
    result.contractAddress = address(deployment.destination.contractAddress);
    result.registrar = await rpc.contract(result.contractAddress);
    result.registrationCount = (await rpc.read(result.contractAddress, 'registrationCount'))[0].toString();
  }
  const account = signer ?? result.registrar;
  if (account) {
    result.signer = address(account);
    result.balanceWei = BigInt(await rpc.call('eth_getBalance', [result.signer, 'latest'])).toString();
    result.hasTestGas = BigInt(result.balanceWei) > 0n;
    if (result.registrar) result.authorizedRegistrar = result.registrar === result.signer;
  }
  return result; // This function never loads or unlocks a signer.
}

function publicOperation(op, reason) {
  return {
    schemaVersion: '1.0.0', kind: op.kind, state: op.state, operationId: op.operationId,
    destination: op.destination, txHash: op.txHash, registrar: op.sender,
    ...(op.evidence ? { evidence: op.evidence } : {}),
    ...(op.receipt && op.state === 'confirmed' ? { receipt: op.receipt } : {}),
    ...(reason ? { reason } : {}),
  };
}

async function receiptTransaction(rpc, op, receipt) {
  ensure(receipt.transactionHash?.toLowerCase() === op.txHash.toLowerCase(), 'RECEIPT_MISMATCH');
  ensure(receipt.status === '0x1', 'TRANSACTION_REVERTED');
  ensure(hexHash(receipt.blockHash), 'RECEIPT_MISMATCH');
  const block = await rpc.call('eth_getBlockByNumber', [receipt.blockNumber, false]);
  ensure(block?.hash?.toLowerCase() === receipt.blockHash.toLowerCase(), 'RECEIPT_NOT_CANONICAL');
  const tx = await rpc.call('eth_getTransactionByHash', [op.txHash]);
  ensure(tx && tx.hash?.toLowerCase() === op.txHash.toLowerCase() && address(tx.from) === op.sender, 'TRANSACTION_MISMATCH');
  ensure(tx.blockHash?.toLowerCase() === receipt.blockHash.toLowerCase(), 'TRANSACTION_MISMATCH');
  ensure(tx.chainId == null || BigInt(tx.chainId) === BigInt(op.destination.chainId), 'TRANSACTION_MISMATCH');
  const expectedData = op.kind === 'deploy'
    ? artifact.bytecode + abi.encodeDeploy([op.sender]).slice(2) : registerData(op.evidence);
  ensure((tx.input ?? tx.data)?.toLowerCase() === expectedData.toLowerCase(), 'TRANSACTION_MISMATCH');
  ensure(BigInt(tx.value) === 0n, 'TRANSACTION_MISMATCH');
  return tx;
}

async function confirmRegistration(rpc, op, receipt) {
  const tx = await receiptTransaction(rpc, op, receipt);
  ensure(address(tx.to) === address(op.destination.contractAddress), 'TRANSACTION_MISMATCH');
  const registrar = await rpc.contract(op.destination.contractAddress);
  ensure(registrar === op.sender, 'REGISTRAR_MISMATCH');
  const matches = [];
  for (const log of receipt.logs ?? []) {
    if (address(log.address) !== address(op.destination.contractAddress)) continue;
    let event;
    try { event = abi.parseLog(log); } catch { continue; }
    if (event?.name !== 'DocumentRegistered') continue;
    ensure(!log.removed && event.args.referenceId === referenceId(op.evidence)
      && event.args.version === BigInt(op.evidence.version)
      && event.args.digest === '0x' + op.evidence.sha256 && address(event.args.registrar) === op.sender,
    'EVENT_MISMATCH');
    matches.push(log);
  }
  ensure(matches.length === 1, 'EVENT_MISMATCH');
  const stored = (await rpc.read(op.destination.contractAddress, 'getHash', [referenceId(op.evidence), op.evidence.version]))[0];
  ensure(stored === '0x' + op.evidence.sha256, 'CONTRACT_READ_MISMATCH');
  return {
    txHash: op.txHash, blockNumber: Number(BigInt(receipt.blockNumber)), blockHash: receipt.blockHash,
    eventIndex: Number(BigInt(matches[0].logIndex)),
  };
}

async function reconcile(store, op, rpc) {
  await rpc.checkChain(op.destination.chainId);
  const until = Date.now() + rpc.config.waitMs;
  do {
    const receipt = await rpc.call('eth_getTransactionReceipt', [op.txHash]);
    if (receipt) {
      if (receipt.status === '0x0') {
        op.state = 'failed'; store.update(op);
        return publicOperation(op, 'TRANSACTION_REVERTED');
      }
      if (op.kind === 'deploy') {
        const tx = await receiptTransaction(rpc, op, receipt);
        ensure(tx.to == null && address(receipt.contractAddress) === op.destination.contractAddress, 'DEPLOYMENT_MISMATCH');
        ensure(await rpc.contract(op.destination.contractAddress) === op.sender, 'REGISTRAR_MISMATCH');
        op.receipt = { txHash: op.txHash, blockNumber: Number(BigInt(receipt.blockNumber)), blockHash: receipt.blockHash };
      } else op.receipt = await confirmRegistration(rpc, op, receipt);
      op.state = 'confirmed'; store.update(op);
      return publicOperation(op);
    }
    if (op.state === 'confirmed') { op.state = 'uncertain'; store.update(op); }
    if (Date.now() < until) await sleep(Math.min(250, until - Date.now()));
  } while (Date.now() < until);
  return publicOperation(op, 'RECONCILIATION_PENDING');
}

async function prepare({ store, key, inputFingerprint, kind, request, deployment, catalog, env }) {
  const config = profile(catalog, undefined, env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  const rpc = new Rpc(config);
  await rpc.checkChain(43113); // Before even opening the secret files.
  let destination;
  if (kind === 'register') {
    if (typeof deployment === 'function') deployment = deployment();
    ensure(deployment?.state === 'confirmed' && deployment.kind === 'deploy', 'CONFIRMED_DEPLOYMENT_REQUIRED');
    destination = validateDestination(deployment.destination);
    ensure(destination.chainId === 43113 && destination.rpcProfileId === config.id, 'ORIGIN_PROFILE_MISMATCH');
    await rpc.contract(destination.contractAddress);
    const existingHash = (await rpc.read(destination.contractAddress, 'getHash', [referenceId(request.evidence), request.evidence.version]))[0];
    ensure(existingHash === '0x' + '0'.repeat(64), 'ALREADY_REGISTERED_USE_ORIGINAL_EVIDENCE');
  }
  const wallet = await unlock(env);
  if (kind === 'register') ensure(await rpc.contract(destination.contractAddress) === wallet.address, 'UNAUTHORIZED_SIGNER');
  return store.transaction(async () => {
    // Recheck after acquiring SQLite's cross-process write lock.
    const existing = store.get(key);
    if (existing) { ensure(existing.fingerprint === inputFingerprint, 'IDEMPOTENCY_CONFLICT'); return existing; }
    ensure(!store.outstanding(wallet.address, 43113), 'SIGNER_HAS_UNRESOLVED_TRANSACTION');
    const nonce = Number(BigInt(await rpc.call('eth_getTransactionCount', [wallet.address, 'pending'])));
    ensure(BigInt(await rpc.call('eth_getBalance', [wallet.address, 'latest'])) > 0n, 'INSUFFICIENT_TEST_AVAX');
    const data = kind === 'deploy' ? artifact.bytecode + abi.encodeDeploy([wallet.address]).slice(2) : registerData(request.evidence);
    if (kind === 'deploy') destination = {
      deploymentId: randomUUID(), chainId: 43113,
      contractAddress: getCreateAddress({ from: wallet.address, nonce }),
      contractVersion: artifact.contractVersion, abiVersion: '1.0.0', codeHash, rpcProfileId: config.id,
    };
    const call = { from: wallet.address, data, value: '0x0', ...(kind === 'register' ? { to: destination.contractAddress } : {}) };
    const estimate = BigInt(await rpc.call('eth_estimateGas', [call]));
    const gasLimit = (estimate * 120n + 99n) / 100n;
    const gasPrice = BigInt(await rpc.call('eth_gasPrice'));
    const cost = gasLimit * gasPrice;
    const limit = parseEther(config.maxTransactionFeeAvax ?? '0.01');
    ensure(gasLimit > 0n && gasLimit <= 2000000n && gasPrice > 0n && limit > 0n && cost <= limit, 'TEST_GAS_BUDGET_EXCEEDED');
    ensure(BigInt(await rpc.call('eth_getBalance', [wallet.address, 'latest'])) >= cost, 'INSUFFICIENT_TEST_AVAX');
    await rpc.checkChain(43113); // Fresh check immediately before signing; no cached network assumption.
    const rawTransaction = await wallet.signTransaction({
      chainId: 43113, type: 0, nonce, gasLimit, gasPrice, data, value: 0,
      ...(kind === 'register' ? { to: destination.contractAddress } : {}),
    });
    const op = {
      key, fingerprint: inputFingerprint, kind, state: 'prepared', destination,
      operationId: request?.operationId ?? randomUUID(), sender: wallet.address, nonce,
      ...(request ? { evidence: request.evidence } : {}),
      txHash: keccak256(rawTransaction), rawTransaction,
    };
    store.insert(op); // FULL synchronous commit happens before any broadcast.
    return op;
  });
}

export async function writeOperation({ store, catalog, request, deployment, env = process.env, simulateTimeout = false }) {
  if (request) validateRequest(request);
  const kind = request ? 'register' : 'deploy';
  const key = request ? `register:${request.scope.organizationId}:${request.idempotencyKey}` : `deploy:${catalog.activeProfile}`;
  const inputFingerprint = request ? replayFingerprint(request) : fingerprint({ kind, codeHash, profileId: catalog.activeProfile });
  let op = store.get(key);
  if (op) ensure(op.fingerprint === inputFingerprint, 'IDEMPOTENCY_CONFLICT');
  else op = await prepare({ store, key, inputFingerprint, kind, request, deployment, catalog, env });
  const rpc = origin(catalog, op.destination, env); // Active profile is never used on retries.
  await rpc.checkChain(op.destination.chainId);
  if (op.state === 'failed') return publicOperation(op, 'TRANSACTION_REVERTED');
  if (op.state === 'prepared') {
    const claimed = await store.transaction(() => {
      op = store.get(key);
      if (op.state !== 'prepared') return false;
      op.state = 'uncertain'; store.update(op); return true;
    });
    if (claimed) {
      try {
        const returnedHash = await rpc.call('eth_sendRawTransaction', [op.rawTransaction]);
        ensure(returnedHash?.toLowerCase() === op.txHash.toLowerCase(), 'BROADCAST_HASH_MISMATCH');
        if (simulateTimeout) throw new GatewayError('SIMULATED_POST_SUBMIT_TIMEOUT');
        op.state = 'submitted'; store.update(op);
      } catch (error) {
        return publicOperation(op, error instanceof GatewayError ? error.code : 'BROADCAST_UNCERTAIN');
      }
    }
  }
  try { return await reconcile(store, op, rpc); }
  catch (error) {
    // No automatic resend, replacement, nonce reuse, or new signature after uncertainty.
    op.state = 'uncertain'; store.update(op);
    return publicOperation(op, error instanceof GatewayError ? error.code : 'RECONCILIATION_UNAVAILABLE');
  }
}

async function verifyProof(catalog, evidence, candidateHash, env) {
  ensure(evidence?.schemaVersion === '1.0.0' && evidence.kind === 'register', 'INVALID_EVIDENCE_FILE');
  validateEvidence(evidence.evidence);
  const candidate = candidateHash ?? evidence.evidence.sha256;
  ensure(validHash(candidate), 'INVALID_COPY_HASH');
  const rpc = origin(catalog, evidence.destination, env);
  await rpc.checkChain(evidence.destination.chainId);
  ensure(hexHash(evidence.txHash), 'INVALID_EVIDENCE_FILE');
  if (evidence.state !== 'confirmed' || !evidence.receipt) return { status: 'not_verifiable', reason: 'REGISTRATION_PENDING' };
  const receipt = await rpc.call('eth_getTransactionReceipt', [evidence.txHash]);
  if (!receipt) return { status: 'not_verifiable', reason: 'RECEIPT_UNAVAILABLE' };
  const checked = await confirmRegistration(rpc, { ...evidence, sender: address(evidence.registrar) }, receipt);
  ensure(evidence.receipt.txHash === checked.txHash && evidence.receipt.blockNumber === checked.blockNumber
    && evidence.receipt.blockHash === checked.blockHash && evidence.receipt.eventIndex === checked.eventIndex, 'RECEIPT_MISMATCH');
  return {
    status: candidate === evidence.evidence.sha256 ? 'match' : 'mismatch',
    chainId: evidence.destination.chainId, contractAddress: evidence.destination.contractAddress,
    txHash: evidence.txHash, receipt: checked,
    checks: { receiptSuccessful: true, eventMatches: true, readMatches: true },
  };
}

export async function verify(catalog, evidence, candidateHash, env = process.env) {
  try { return await verifyProof(catalog, evidence, candidateHash, env); }
  catch (error) {
    if (error instanceof GatewayError && error.code.startsWith('RPC_')) {
      return { status: 'not_verifiable', reason: error.code };
    }
    throw error;
  }
}
