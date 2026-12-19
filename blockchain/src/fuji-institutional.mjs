/**
 * Despliegue institucional FJ-0001 en Fuji C-Chain 43113.
 * Preflight de solo lectura. Resume solo concilia. Las escrituras Fuji exigen
 * un archivo local de autorización CTO. No imprime secretos ni raw transactions.
 */
import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { lstatSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { stdin, stdout } from 'node:process';
import {
  Interface, Transaction, Wallet, decryptKeystoreJson, formatEther, getAddress, getCreateAddress, keccak256, parseEther,
} from 'ethers';
import solc from 'solc';
import {
  GatewayError, address, artifact, codeHash, ensure, fingerprint, jsonFile, profile,
} from './common.mjs';
import { InstitutionalJournal } from './fuji-journal.mjs';
import { Rpc } from './rpc.mjs';

export const INSTITUTIONAL_PROFILE = 'fuji-fojasia-institutional';
export const HISTORICAL_PROFILE = 'fuji-c-chain';
export const AUTHORIZATION_FILE_ENV = 'FOJASIA_CTO_AUTHORIZATION_FILE';
export const ROLE_INDEX = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
export const ROLE_ORGANIZATION = {
  requester: 'requester', source: 'source', receiver: 'recipient', reviewer: 'recipient', verifier: 'recipient',
};
export const PLAN = [
  { key: 'ParticipantRegistry.deploy', signer: 'owner', kind: 'deploy', contract: 'ParticipantRegistry' },
  { key: 'ParticipantRegistry.addOrganization.requester', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'addOrganization' },
  { key: 'ParticipantRegistry.addOrganization.source', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'addOrganization' },
  { key: 'ParticipantRegistry.addOrganization.recipient', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'addOrganization' },
  { key: 'ParticipantRegistry.setRole.requester', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'setRole' },
  { key: 'ParticipantRegistry.setRole.source', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'setRole' },
  { key: 'ParticipantRegistry.setRole.receiver', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'setRole' },
  { key: 'ParticipantRegistry.setRole.reviewer', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'setRole' },
  { key: 'ParticipantRegistry.setRole.verifier', signer: 'owner', kind: 'call', contract: 'ParticipantRegistry', method: 'setRole' },
  { key: 'HandoffRegistry.deploy', signer: 'owner', kind: 'deploy', contract: 'HandoffRegistry' },
  { key: 'DocumentRegistry.deploy', signer: 'registrar', kind: 'deploy', contract: 'DocumentRegistry' },
  { key: 'CaseRegistry.deploy', signer: 'owner', kind: 'deploy', contract: 'CaseRegistry' },
  { key: 'ApprovalRegistry.deploy', signer: 'owner', kind: 'deploy', contract: 'ApprovalRegistry' },
  { key: 'ManifestRegistry.deploy', signer: 'owner', kind: 'deploy', contract: 'ManifestRegistry' },
  { key: 'CaseRegistry.setFinalizer', signer: 'owner', kind: 'call', contract: 'CaseRegistry', method: 'setFinalizer' },
];
export const AUTHORIZED_OPERATIONS = PLAN.map(step => step.key);
export const BUDGET_LIMITS = {
  maxTransactionFeeAvax: '0.01',
  maxTotalFeeAvax: '0.15',
  ownerMaxFeeAvax: '0.14',
  registrarMaxFeeAvax: '0.01',
};
export const E2E_SCENARIOS = {
  rejection: { requester: 1, source: 1, receiver: 1, reviewer: 1, registrar: 0, verifier: 0, owner: 0 },
  approval: { requester: 1, source: 1, receiver: 1, reviewer: 2, registrar: 2, verifier: 0, owner: 0 },
};

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const REPO = resolve(ROOT, '..');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const hexHash = value => typeof value === 'string' && /^0x[0-9a-f]{64}$/i.test(value);
const ZERO = '0x0000000000000000000000000000000000000000';
const FLOW_CONTRACTS = ['ParticipantRegistry', 'HandoffRegistry', 'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry'];

export function currentCommit() {
  return execFileSync('git', ['rev-parse', 'HEAD'], { cwd: REPO, encoding: 'utf8' }).trim();
}

export function gitTreeClean() {
  return execFileSync('git', ['status', '--porcelain'], { cwd: REPO, encoding: 'utf8' }).trim() === '';
}

export function assertCleanGitTree() {
  ensure(gitTreeClean(), 'GIT_TREE_NOT_CLEAN');
}

export function loadPublicConfig(path) {
  return jsonFile(path);
}

export function classifyRpc(url) {
  let parsed;
  try { parsed = new URL(url); }
  catch { throw new GatewayError('INVALID_RPC_URL'); }
  ensure(!parsed.username && !parsed.password && !parsed.hash, 'INVALID_RPC_URL');
  if (parsed.protocol === 'https:') return 'fuji-https';
  if (parsed.protocol === 'http:' && ['127.0.0.1', '[::1]'].includes(parsed.hostname)) return 'anvil-loopback';
  throw new GatewayError('HTTPS_RPC_REQUIRED');
}

export function institutionalProfile(catalog, env = process.env) {
  ensure(catalog.activeProfile === HISTORICAL_PROFILE, 'ACTIVE_PROFILE_MUST_REMAIN_HISTORICAL');
  const config = profile(catalog, INSTITUTIONAL_PROFILE, env);
  ensure(config.chainId === 43113, 'FUJI_ONLY');
  return { ...config, rpcKind: classifyRpc(config.url) };
}

function checksum(value, code = 'INVALID_ADDRESS') {
  try { return address(value); }
  catch { throw new GatewayError(code); }
}

function optionalAddress(value) {
  if (value == null || value === '') return '';
  return checksum(value);
}

function bytes32(value, code = 'INVALID_ORGANIZATION') {
  ensure(typeof value === 'string' && /^0x[0-9a-fA-F]{64}$/.test(value) && !/^0x0{64}$/i.test(value), code);
  return value.toLowerCase();
}

export function validatePublicPlan(config) {
  ensure(config?.schemaVersion === '1.0.0' && config.chainId === 43113, 'INVALID_PUBLIC_CONFIG');
  ensure(config.profileId === INSTITUTIONAL_PROFILE, 'INVALID_PUBLIC_CONFIG');
  const owner = checksum(config.owner, 'INVALID_OWNER');
  const registrar = checksum(config.registrar, 'INVALID_REGISTRAR');
  ensure(owner !== registrar, 'OWNER_REGISTRAR_MUST_DIFFER');
  const historical = {
    address: checksum(config.historicalDocumentRegistry?.address, 'INVALID_HISTORICAL_REGISTRY'),
    registrar: checksum(config.historicalDocumentRegistry?.registrar, 'INVALID_HISTORICAL_REGISTRAR'),
    contractVersion: config.historicalDocumentRegistry?.contractVersion,
    codeHash: config.historicalDocumentRegistry?.codeHash,
    txHash: config.historicalDocumentRegistry?.txHash,
  };
  ensure(historical.contractVersion === '1.0.0' && historical.codeHash === codeHash, 'HISTORICAL_DESCRIPTOR_MISMATCH');
  ensure(hexHash(historical.txHash), 'HISTORICAL_DESCRIPTOR_MISMATCH');
  ensure(historical.address !== owner && historical.registrar !== registrar, 'HISTORICAL_REGISTRY_MUST_BE_PRESERVED');
  const organizations = {
    requester: bytes32(config.organizations?.requester),
    source: bytes32(config.organizations?.source),
    recipient: bytes32(config.organizations?.recipient),
  };
  ensure(new Set(Object.values(organizations)).size === 3, 'ORGANIZATIONS_NOT_DISTINCT');
  const roles = Object.fromEntries(Object.keys(ROLE_INDEX).map(role => [role, optionalAddress(config.roles?.[role])]));
  const filled = Object.values(roles).filter(Boolean);
  const rolesComplete = filled.length === 5;
  if (filled.length) {
    ensure(new Set(filled).size === filled.length, 'ROLE_ADDRESSES_NOT_DISTINCT');
    for (const roleAddress of filled) {
      ensure(roleAddress !== owner && roleAddress !== registrar, 'ROLE_MUST_NOT_MATCH_OWNER_OR_REGISTRAR');
    }
  }
  if (rolesComplete) {
    ensure(new Set([owner, registrar, ...Object.values(roles)]).size === 7, 'WALLET_UNIQUENESS_FAILED');
  }
  return { owner, registrar, historical, organizations, roles, rolesComplete };
}

export function canonicalPlan(publicConfig) {
  const validated = validatePublicPlan(publicConfig);
  ensure(validated.rolesComplete, 'ROLE_ADDRESSES_PENDING');
  return {
    schemaVersion: '1.0.0',
    issue: 77,
    chainId: 43113,
    profileId: INSTITUTIONAL_PROFILE,
    gate: 'PREPARE_ONLY',
    owner: validated.owner,
    registrar: validated.registrar,
    historicalDocumentRegistry: validated.historical.address,
    organizations: validated.organizations,
    roles: validated.roles,
    operations: AUTHORIZED_OPERATIONS,
    budget: BUDGET_LIMITS,
    steps: PLAN.map((step, index) => ({
      order: index + 1, key: step.key, signer: step.signer, kind: step.kind, contract: step.contract,
      ...(step.method ? { method: step.method } : {}),
    })),
  };
}

export function canonicalPlanHash(publicConfig) {
  return fingerprint(canonicalPlan(publicConfig));
}

export function compileInstitutional() {
  const sources = Object.fromEntries([...FLOW_CONTRACTS, 'DocumentRegistry'].map(name => {
    const path = `contracts/${name}.sol`;
    return [path, { content: readFileSync(path, 'utf8') }];
  }));
  const output = JSON.parse(solc.compile(JSON.stringify({
    language: 'Solidity', sources,
    settings: {
      optimizer: { enabled: true, runs: 200 }, evmVersion: 'paris',
      outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object', 'evm.deployedBytecode.immutableReferences'] } },
    },
  })));
  const errors = output.errors?.filter(result => result.severity === 'error') ?? [];
  if (errors.length) throw new Error(errors.map(error => error.formattedMessage).join('\n'));
  const compiled = Object.fromEntries(FLOW_CONTRACTS.map(name => {
    const item = output.contracts[`contracts/${name}.sol`][name];
    return [name, {
      contractName: name, abi: item.abi, bytecode: `0x${item.evm.bytecode.object}`,
      deployedBytecode: `0x${item.evm.deployedBytecode.object}`,
      immutableReferences: item.evm.deployedBytecode.immutableReferences ?? {},
    }];
  }));
  compiled.DocumentRegistry = {
    contractName: 'DocumentRegistry', abi: artifact.abi, bytecode: artifact.bytecode,
    deployedBytecode: artifact.deployedBytecode, contractVersion: artifact.contractVersion,
    immutableReferences: {},
  };
  return compiled;
}

export function artifactHash(compiled = compileInstitutional()) {
  return fingerprint(Object.fromEntries(Object.entries(compiled).map(([name, item]) => [name, {
    bytecode: item.bytecode, deployedBytecode: item.deployedBytecode, abi: item.abi,
  }])));
}

const E2E_GAS = {
  open: 90_000n, deliver: 140_000n, acknowledge: 70_000n, decide: 90_000n, register: 100_000n, finalize: 180_000n,
};
const E2E_WRITE_GAS = {
  requester: E2E_GAS.open, source: E2E_GAS.deliver, receiver: E2E_GAS.acknowledge,
  reviewerDecide: E2E_GAS.decide, reviewerFinalize: E2E_GAS.finalize, registrar: E2E_GAS.register,
};

function buffered(gas) { return (gas * 120n + 99n) / 100n; }

export function projectedE2eBudget(gasPrice) {
  const fee = writes => {
    const table = {
      requester: buffered(E2E_WRITE_GAS.requester),
      source: buffered(E2E_WRITE_GAS.source),
      receiver: buffered(E2E_WRITE_GAS.receiver),
      reviewer: 0n,
      registrar: buffered(E2E_WRITE_GAS.registrar),
      verifier: 0n,
      owner: 0n,
    };
    return table;
  };
  const scenarioFee = (scenario, role) => {
    if (role === 'reviewer') {
      const decide = scenario.reviewer >= 1 ? buffered(E2E_WRITE_GAS.reviewerDecide) : 0n;
      const finalize = scenario.reviewer >= 2 ? buffered(E2E_WRITE_GAS.reviewerFinalize) : 0n;
      return (decide + finalize) * gasPrice;
    }
    return buffered(role === 'registrar' ? E2E_WRITE_GAS.registrar : (E2E_WRITE_GAS[role] ?? 0n)) * gasPrice * BigInt(scenario[role] ?? 0);
  };
  const scenarios = Object.fromEntries(Object.entries(E2E_SCENARIOS).map(([name, scenario]) => [name, {
    writes: scenario,
    fees: Object.fromEntries(Object.keys(scenario).map(role => [role, {
      writes: scenario[role], feeWei: scenarioFee(scenario, role).toString(), feeAvax: formatEther(scenarioFee(scenario, role)),
    }])),
  }]));
  const combined = Object.fromEntries(['owner', 'registrar', 'requester', 'source', 'receiver', 'reviewer', 'verifier'].map(role => {
    const feeWei = scenarioFee(E2E_SCENARIOS.rejection, role) + scenarioFee(E2E_SCENARIOS.approval, role);
    return [role, {
      writes: E2E_SCENARIOS.rejection[role] + E2E_SCENARIOS.approval[role],
      feeWei: feeWei.toString(), feeAvax: formatEther(feeWei),
    }];
  }));
  void fee;
  return { kind: 'projected', scenarios, twoE2e: combined };
}

function inspectSecretPath(path, { directory = false } = {}) {
  ensure(typeof path === 'string' && path.length > 0, directory ? 'SECRET_DIRECTORY_UNAVAILABLE' : 'SIGNER_NOT_CONFIGURED');
  let stat;
  try { stat = lstatSync(path); }
  catch { throw new GatewayError(directory ? 'SECRET_DIRECTORY_UNAVAILABLE' : 'SECRET_FILE_UNAVAILABLE'); }
  ensure(!stat.isSymbolicLink(), directory ? 'INSECURE_SECRET_DIRECTORY' : 'INSECURE_SECRET_FILE');
  if (directory) {
    ensure(stat.isDirectory() && (stat.mode & 0o077) === 0, 'INSECURE_SECRET_DIRECTORY');
    return { path, mode: '0700' };
  }
  ensure(stat.isFile() && (stat.mode & 0o077) === 0, 'INSECURE_SECRET_FILE');
  return { path, mode: '0600', size: stat.size };
}

export function inspectKeystoreAddress(path, expected, label) {
  inspectSecretPath(path);
  inspectSecretPath(dirname(path), { directory: true });
  let parsed;
  try { parsed = JSON.parse(readFileSync(path, 'utf8')); }
  catch { throw new GatewayError('KEYSTORE_UNREADABLE'); }
  const crypto = parsed?.crypto ?? parsed?.Crypto;
  ensure(parsed && Number(parsed.version) === 3 && crypto && typeof crypto === 'object', 'KEYSTORE_NOT_WEB3_V3');
  const derived = checksum(parsed.address?.startsWith('0x') ? parsed.address : `0x${parsed.address}`, 'KEYSTORE_ADDRESS_INVALID');
  ensure(derived === expected, `${label}_KEYSTORE_ADDRESS_MISMATCH`);
  return { address: derived, version: 3, unlocked: false };
}

function secretFile(path, maxBytes) {
  const info = inspectSecretPath(path);
  ensure(info.size <= maxBytes, 'INSECURE_SECRET_FILE');
  return readFileSync(path, 'utf8');
}

export async function readOwnerPasswordInteractive() {
  ensure(stdin.isTTY && stdout.isTTY, 'OWNER_PASSWORD_TTY_REQUIRED');
  stdout.write('Contraseña del keystore Owner (no se muestra): ');
  return new Promise((resolve, reject) => {
    let buffer = '';
    const onData = char => {
      const text = char.toString('utf8');
      if (text === '\n' || text === '\r' || text === '\u0004') {
        stdin.removeListener('data', onData);
        stdin.setRawMode(false);
        stdin.pause();
        stdout.write('\n');
        resolve(buffer);
      } else if (text === '\u0003') {
        stdin.removeListener('data', onData);
        stdin.setRawMode(false);
        reject(new GatewayError('OWNER_PASSWORD_ABORTED'));
      } else if (text === '\u007f') buffer = buffer.slice(0, -1);
      else buffer += text;
    };
    stdin.setRawMode(true);
    stdin.resume();
    stdin.on('data', onData);
  });
}

async function decryptWallet(path, password, failCode) {
  let parsed;
  try { parsed = JSON.parse(readFileSync(path, 'utf8')); }
  catch { throw new GatewayError('KEYSTORE_UNREADABLE'); }
  const { address: _declared, ...payload } = parsed;
  let account;
  try { account = await decryptKeystoreJson(JSON.stringify(payload), password); }
  catch { throw new GatewayError(failCode); }
  return new Wallet(account.privateKey);
}

async function unlockOwner(env, expected, readPassword) {
  inspectKeystoreAddress(env.FOJASIA_OWNER_KEYSTORE, expected, 'OWNER');
  const password = await readPassword();
  ensure(typeof password === 'string' && password.length > 0, 'OWNER_PASSWORD_REQUIRED');
  const wallet = await decryptWallet(env.FOJASIA_OWNER_KEYSTORE, password, 'OWNER_UNLOCK_FAILED');
  ensure(wallet.address === expected, 'OWNER_DERIVED_ADDRESS_MISMATCH');
  return wallet;
}

async function unlockRegistrar(env, expected) {
  inspectKeystoreAddress(env.FOJASIA_KEYSTORE, expected, 'REGISTRAR');
  const password = secretFile(env.FOJASIA_PASSWORD_FILE, 65536).replace(/\r?\n$/, '');
  const wallet = await decryptWallet(env.FOJASIA_KEYSTORE, password, 'SIGNER_UNLOCK_FAILED');
  ensure(wallet.address === expected, 'REGISTRAR_DERIVED_ADDRESS_MISMATCH');
  return wallet;
}

function inspectCustody(env, validated) {
  const custody = { owner: { configured: false }, registrar: { configured: false } };
  if (env.FOJASIA_OWNER_KEYSTORE) custody.owner = { configured: true, ...inspectKeystoreAddress(env.FOJASIA_OWNER_KEYSTORE, validated.owner, 'OWNER') };
  if (env.FOJASIA_KEYSTORE) custody.registrar = { configured: true, ...inspectKeystoreAddress(env.FOJASIA_KEYSTORE, validated.registrar, 'REGISTRAR') };
  return custody;
}

function constructorData(compiled, name, args) {
  return compiled[name].bytecode + new Interface(compiled[name].abi).encodeDeploy(args).slice(2);
}

function callData(compiled, name, method, args) {
  return new Interface(compiled[name].abi).encodeFunctionData(method, args);
}

async function rpcQuantity(rpc, method, params = []) {
  return BigInt(await rpc.call(method, params));
}

async function inspectNetwork(rpc, rpcConfig) {
  await rpc.checkChain(43113);
  const netVersion = await rpc.call('net_version').catch(() => '43113');
  ensure(String(netVersion) === '43113' || Number(netVersion) === 43113, 'NETWORK_REFERENCE_MISMATCH');
  if (rpcConfig.rpcKind === 'fuji-https') {
    const url = new URL(rpcConfig.url);
    ensure(url.protocol === 'https:', 'HTTPS_RPC_REQUIRED');
  }
  return {
    chainId: 43113, netVersion: String(netVersion), rpcKind: rpcConfig.rpcKind,
    profileId: INSTITUTIONAL_PROFILE, canonicalNetwork: 'avalanche-fuji-c-chain',
  };
}

async function inspectHistorical(rpc, historical) {
  const registrar = await rpc.contract(historical.address);
  ensure(registrar === historical.registrar, 'HISTORICAL_REGISTRAR_MISMATCH');
  const receipt = await rpc.call('eth_getTransactionReceipt', [historical.txHash]);
  ensure(receipt && receipt.status === '0x1', 'HISTORICAL_RECEIPT_UNAVAILABLE');
  ensure(getAddress(receipt.contractAddress) === historical.address, 'HISTORICAL_RECEIPT_MISMATCH');
  const code = await rpc.call('eth_getCode', [historical.address, 'latest']);
  ensure(keccak256(code) === codeHash, 'HISTORICAL_CODEHASH_MISMATCH');
  return {
    address: historical.address, registrar, contractVersion: '1.0.0', codeHash,
    txHash: historical.txHash, blockNumber: Number(BigInt(receipt.blockNumber)),
    blockHash: receipt.blockHash, preserved: true,
  };
}

function projectedCallGas(kind) {
  return kind === 'deploy' ? 1_200_000n : 120_000n;
}

async function estimateStep(rpc, compiled, plan, config, addresses, gasPrice, maxFee) {
  const from = plan.signer === 'owner' ? config.owner : config.registrar;
  let estimated = projectedCallGas(plan.kind);
  let source = 'projected';
  try {
    if (plan.kind === 'deploy' && (plan.contract === 'ParticipantRegistry' || plan.contract === 'DocumentRegistry')) {
      const args = plan.contract === 'ParticipantRegistry' ? [config.owner] : [config.registrar];
      estimated = await rpcQuantity(rpc, 'eth_estimateGas', [{ from, data: constructorData(compiled, plan.contract, args), value: '0x0' }]);
      source = 'rpc';
    } else if (plan.kind === 'deploy') {
      const args = deployArgs(plan.contract, addresses, config);
      if (args) {
        estimated = await rpcQuantity(rpc, 'eth_estimateGas', [{ from, data: constructorData(compiled, plan.contract, args), value: '0x0' }]);
        source = 'rpc';
      }
    } else if (addresses[plan.contract]) {
      estimated = await rpcQuantity(rpc, 'eth_estimateGas', [{
        from, to: addresses[plan.contract], data: callData(compiled, plan.contract, plan.method, callArgs(plan, addresses, config)), value: '0x0',
      }]);
      source = 'rpc';
    }
  } catch {
    source = 'projected';
    estimated = projectedCallGas(plan.kind);
  }
  const gasLimit = buffered(estimated);
  const cost = gasLimit * gasPrice;
  ensure(gasLimit > 0n && gasLimit <= 2_000_000n && cost <= maxFee, 'TEST_GAS_BUDGET_EXCEEDED');
  return {
    step: plan.key, signer: plan.signer, from, gasEstimate: estimated.toString(),
    gasLimit: gasLimit.toString(), feeWei: cost.toString(), feeAvax: formatEther(cost),
    source, kind: source === 'rpc' ? 'estimate' : 'projection',
  };
}

function deployArgs(name, addresses, config) {
  if (name === 'ParticipantRegistry') return [config.owner];
  if (name === 'HandoffRegistry' && addresses.ParticipantRegistry) return [addresses.ParticipantRegistry];
  if (name === 'DocumentRegistry') return [config.registrar];
  if (name === 'CaseRegistry' && addresses.ParticipantRegistry) return [addresses.ParticipantRegistry];
  if (name === 'ApprovalRegistry' && addresses.CaseRegistry && addresses.HandoffRegistry) {
    return [addresses.CaseRegistry, addresses.HandoffRegistry];
  }
  if (name === 'ManifestRegistry' && addresses.DocumentRegistry && addresses.ApprovalRegistry) {
    return [addresses.DocumentRegistry, addresses.ApprovalRegistry];
  }
  return undefined;
}

function callArgs(plan, addresses, config) {
  if (plan.method === 'addOrganization') return [config.organizations[plan.key.split('.').at(-1)]];
  if (plan.method === 'setRole') {
    const role = plan.key.split('.').at(-1);
    return [config.organizations[ROLE_ORGANIZATION[role]], config.roles[role], ROLE_INDEX[role], true];
  }
  if (plan.method === 'setFinalizer') return [addresses.ManifestRegistry];
  throw new GatewayError('UNKNOWN_STEP');
}

function budgetFromEstimates(estimates) {
  const ownerCost = estimates.filter(item => item.signer === 'owner').reduce((sum, item) => sum + BigInt(item.feeWei), 0n);
  const registrarCost = estimates.filter(item => item.signer === 'registrar').reduce((sum, item) => sum + BigInt(item.feeWei), 0n);
  const total = ownerCost + registrarCost;
  ensure(estimates.every(item => BigInt(item.feeWei) <= parseEther(BUDGET_LIMITS.maxTransactionFeeAvax)), 'TEST_GAS_BUDGET_EXCEEDED');
  ensure(ownerCost <= parseEther(BUDGET_LIMITS.ownerMaxFeeAvax), 'OWNER_BUDGET_EXCEEDED');
  ensure(registrarCost <= parseEther(BUDGET_LIMITS.registrarMaxFeeAvax), 'REGISTRAR_BUDGET_EXCEEDED');
  ensure(total <= parseEther(BUDGET_LIMITS.maxTotalFeeAvax), 'TOTAL_BUDGET_EXCEEDED');
  return { ownerCost, registrarCost, total };
}

export function loadAuthorization(path) {
  ensure(typeof path === 'string' && path.length > 0, 'PREPARE_ONLY');
  inspectSecretPath(path);
  inspectSecretPath(dirname(path), { directory: true });
  return jsonFile(path);
}

export function assertAuthorization(authorization, expected) {
  ensure(authorization && typeof authorization === 'object', 'PREPARE_ONLY');
  ensure(authorization.schemaVersion === '1.0.0' && authorization.issue === 77, 'AUTHORIZATION_MISMATCH');
  ensure(authorization.commit === expected.commit, 'AUTHORIZATION_COMMIT_MISMATCH');
  ensure(authorization.planHash === expected.planHash, 'AUTHORIZATION_PLAN_MISMATCH');
  ensure(authorization.artifactHash === expected.artifactHash, 'AUTHORIZATION_ARTIFACT_MISMATCH');
  ensure(authorization.chainId === 43113, 'AUTHORIZATION_CHAIN_MISMATCH');
  ensure(authorization.profileId === INSTITUTIONAL_PROFILE, 'AUTHORIZATION_PROFILE_MISMATCH');
  ensure(authorization.rpcUrl === expected.rpcUrl, 'AUTHORIZATION_RPC_MISMATCH');
  ensure(authorization.owner === expected.owner && authorization.registrar === expected.registrar, 'AUTHORIZATION_SIGNER_MISMATCH');
  ensure(Array.isArray(authorization.operations) && authorization.operations.join() === AUTHORIZED_OPERATIONS.join(), 'AUTHORIZATION_OPERATIONS_MISMATCH');
  ensure(authorization.budget?.maxTransactionFeeAvax === BUDGET_LIMITS.maxTransactionFeeAvax, 'AUTHORIZATION_BUDGET_MISMATCH');
  ensure(authorization.budget?.maxTotalFeeAvax === BUDGET_LIMITS.maxTotalFeeAvax, 'AUTHORIZATION_BUDGET_MISMATCH');
  ensure(authorization.budget?.ownerMaxFeeAvax === BUDGET_LIMITS.ownerMaxFeeAvax, 'AUTHORIZATION_BUDGET_MISMATCH');
  ensure(authorization.budget?.registrarMaxFeeAvax === BUDGET_LIMITS.registrarMaxFeeAvax, 'AUTHORIZATION_BUDGET_MISMATCH');
  ensure(typeof authorization.expiresAt === 'string' && Date.parse(authorization.expiresAt) > Date.now(), 'AUTHORIZATION_EXPIRED');
  return true;
}

function assertFujiWriteAllowed(rpcConfig, env, expected) {
  if (rpcConfig.rpcKind !== 'fuji-https') return { mode: 'anvil' };
  const path = env[AUTHORIZATION_FILE_ENV];
  ensure(typeof path === 'string' && path.length > 0, 'PREPARE_ONLY');
  const authorization = loadAuthorization(path);
  assertAuthorization(authorization, { ...expected, rpcUrl: rpcConfig.url });
  assertCleanGitTree();
  return { mode: 'authorized', authorization };
}

function refreshAuthorization(rpcConfig, env, expected) {
  if (rpcConfig.rpcKind !== 'fuji-https') return;
  assertFujiWriteAllowed(rpcConfig, env, expected);
}

function journalBinding(rpcConfig, planHash, compiled, deploymentId) {
  return {
    planHash,
    deploymentId,
    artifactHash: artifactHash(compiled),
    chainId: 43113,
    network: rpcConfig.rpcKind === 'fuji-https' ? 'avalanche-fuji-c-chain' : 'anvil-loopback',
    rpcProfileId: INSTITUTIONAL_PROFILE,
    environment: rpcConfig.rpcKind === 'fuji-https' ? 'fuji' : 'anvil',
  };
}

function recordedFees(store) {
  return store.list().reduce((acc, op) => {
    const fee = BigInt(op.feeWei ?? 0);
    acc.total += fee;
    if (op.sender) acc.bySender[op.sender] = (acc.bySender[op.sender] ?? 0n) + fee;
    return acc;
  }, { total: 0n, bySender: {} });
}

function assertBudgetLimits({ feeWei, signer, owner, registrar, spent }) {
  const maxTx = parseEther(BUDGET_LIMITS.maxTransactionFeeAvax);
  const ownerMax = parseEther(BUDGET_LIMITS.ownerMaxFeeAvax);
  const registrarMax = parseEther(BUDGET_LIMITS.registrarMaxFeeAvax);
  const totalMax = parseEther(BUDGET_LIMITS.maxTotalFeeAvax);
  ensure(feeWei <= maxTx, 'TEST_GAS_BUDGET_EXCEEDED');
  const ownerSpent = (spent.bySender[owner] ?? 0n) + (signer === owner ? feeWei : 0n);
  const registrarSpent = (spent.bySender[registrar] ?? 0n) + (signer === registrar ? feeWei : 0n);
  ensure(ownerSpent <= ownerMax, 'OWNER_BUDGET_EXCEEDED');
  ensure(registrarSpent <= registrarMax, 'REGISTRAR_BUDGET_EXCEEDED');
  ensure(spent.total + feeWei <= totalMax, 'TOTAL_BUDGET_EXCEEDED');
}

export async function preflight({ catalog, publicConfig, env = process.env, allowAnvil = false }) {
  const validated = validatePublicPlan(publicConfig);
  const rpcConfig = institutionalProfile(catalog, env);
  if (rpcConfig.rpcKind === 'anvil-loopback') ensure(allowAnvil, 'ANVIL_RPC_REJECTED_FOR_FUJI');
  if (rpcConfig.rpcKind === 'fuji-https') ensure(!allowAnvil, 'FUJI_RPC_REQUIRED');
  const rpc = new Rpc(rpcConfig);
  const network = await inspectNetwork(rpc, rpcConfig);
  const latestBlockNumber = Number(await rpcQuantity(rpc, 'eth_blockNumber'));
  const compiled = compileInstitutional();
  const historical = rpcConfig.rpcKind === 'fuji-https'
    ? await inspectHistorical(rpc, validated.historical)
    : { skipped: true, reason: 'ANVIL_HAS_NO_HISTORICAL_FUJI_REGISTRY', expected: validated.historical };
  const walletBalances = {};
  for (const [role, account] of Object.entries({ owner: validated.owner, registrar: validated.registrar, ...validated.roles })) {
    if (!account) continue;
    const wei = await rpcQuantity(rpc, 'eth_getBalance', [account, 'latest']);
    walletBalances[role] = { address: account, wei: wei.toString(), avax: formatEther(wei) };
  }
  const gasPrice = await rpcQuantity(rpc, 'eth_gasPrice');
  ensure(gasPrice > 0n, 'INVALID_GAS_PRICE');
  const maxFee = parseEther(rpcConfig.maxTransactionFeeAvax ?? BUDGET_LIMITS.maxTransactionFeeAvax);
  const estimates = [];
  for (const step of PLAN) estimates.push(await estimateStep(rpc, compiled, step, validated, {}, gasPrice, maxFee));
  const costs = budgetFromEstimates(estimates);
  const custody = inspectCustody(env, validated);
  const e2eBudget = projectedE2eBudget(gasPrice);
  const pending = [];
  if (!validated.rolesComplete) pending.push('ROLE_ADDRESSES_PENDING');
  if (!custody.owner.configured) pending.push('OWNER_KEYSTORE_PENDING');
  if (!custody.registrar.configured) pending.push('REGISTRAR_KEYSTORE_PENDING');
  if (BigInt(walletBalances.owner.wei) < costs.ownerCost) pending.push('OWNER_TEST_AVAX_INSUFFICIENT');
  if (BigInt(walletBalances.registrar.wei) < costs.registrarCost) pending.push('REGISTRAR_TEST_AVAX_INSUFFICIENT');
  const e2ePending = [];
  if (validated.roles.source && BigInt(walletBalances.source?.wei ?? 0) === 0n) e2ePending.push('SOURCE_TEST_AVAX_INSUFFICIENT');
  if (validated.roles.reviewer && BigInt(walletBalances.reviewer?.wei ?? 0) === 0n) e2ePending.push('REVIEWER_TEST_AVAX_INSUFFICIENT');
  pending.push('PENDING_CTO_AUTHORIZATION');
  return {
    status: 'prepare_only', gate: 'PREPARE_ONLY', authorization: 'PENDING_CTO_AUTHORIZATION',
    deploymentReady: pending.filter(item => item !== 'PENDING_CTO_AUTHORIZATION').length === 0,
    e2eReady: e2ePending.length === 0,
    result: pending.filter(item => item !== 'PENDING_CTO_AUTHORIZATION').length === 0 ? 'FUJI_DEPLOYMENT_READY' : 'FUJI_DEPLOYMENT_BLOCKED',
    chainId: 43113, network, rpcKind: rpcConfig.rpcKind, profileId: INSTITUTIONAL_PROFILE,
    activeProfileUnchanged: catalog.activeProfile, latestBlockNumber,
    commit: currentCommit(), artifactHash: artifactHash(compiled),
    owner: validated.owner, registrar: validated.registrar,
    balances: {
      ownerWei: walletBalances.owner.wei, registrarWei: walletBalances.registrar.wei,
      ownerAvax: walletBalances.owner.avax, registrarAvax: walletBalances.registrar.avax,
    },
    wallets: walletBalances,
    planHash: validated.rolesComplete ? canonicalPlanHash(publicConfig) : null,
    e2eBudget, e2ePending, historicalDocumentRegistry: historical,
    organizations: validated.organizations, roles: validated.roles, rolesComplete: validated.rolesComplete,
    custody,
    plan: PLAN.map((step, index) => ({ order: index + 1, ...step, estimate: estimates[index] })),
    budget: {
      gasPriceWei: gasPrice.toString(),
      maxTransactionFeeAvax: BUDGET_LIMITS.maxTransactionFeeAvax,
      maxTotalFeeAvax: BUDGET_LIMITS.maxTotalFeeAvax,
      ownerFeeAvax: formatEther(costs.ownerCost),
      registrarFeeAvax: formatEther(costs.registrarCost),
      totalFeeAvax: formatEther(costs.total),
      ownerLimitAvax: BUDGET_LIMITS.ownerMaxFeeAvax,
      registrarLimitAvax: BUDGET_LIMITS.registrarMaxFeeAvax,
      transactions: PLAN.length,
      projections: estimates.filter(item => item.kind === 'projection').length,
      estimates: estimates.filter(item => item.kind === 'estimate').length,
    },
    pending, signed: false, broadcast: false,
  };
}

function publicOp(op, reason) {
  return {
    key: op.key, state: op.state, txHash: op.txHash, sender: op.sender, nonce: op.nonce,
    contractAddress: op.destination.contractAddress, ...(reason ? { reason } : {}),
    ...(op.receipt ? { receipt: op.receipt } : {}),
  };
}

function publicDescriptorSafe(value) {
  const text = JSON.stringify(value);
  ensure(!/rawTransaction|privateKey|mnemonic/i.test(text), 'PUBLIC_OUTPUT_CONTAINS_SECRET');
  return value;
}

async function confirmReceipt(rpc, op) {
  const receipt = await rpc.call('eth_getTransactionReceipt', [op.txHash]);
  if (!receipt) return undefined;
  ensure(receipt.transactionHash?.toLowerCase() === op.txHash.toLowerCase(), 'RECEIPT_MISMATCH');
  if (receipt.status === '0x0') return { failed: true, receipt };
  ensure(receipt.status === '0x1' && hexHash(receipt.blockHash), 'RECEIPT_MISMATCH');
  const block = await rpc.call('eth_getBlockByNumber', [receipt.blockNumber, false]);
  ensure(block?.hash?.toLowerCase() === receipt.blockHash.toLowerCase(), 'RECEIPT_NOT_CANONICAL');
  const tx = await rpc.call('eth_getTransactionByHash', [op.txHash]);
  ensure(tx && getAddress(tx.from) === op.sender && Number(BigInt(tx.nonce)) === op.nonce && BigInt(tx.value) === 0n, 'TRANSACTION_MISMATCH');
  ensure((tx.input ?? tx.data)?.toLowerCase() === op.data.toLowerCase(), 'TRANSACTION_MISMATCH');
  ensure(keccak256(op.rawTransaction) === op.txHash, 'SIGNED_HASH_MISMATCH');
  if (op.kind === 'deploy') {
    ensure(tx.to == null && getAddress(receipt.contractAddress) === op.destination.contractAddress, 'DEPLOYMENT_MISMATCH');
    const code = await rpc.call('eth_getCode', [op.destination.contractAddress, 'latest']);
    ensure(code && code !== '0x', 'DEPLOYMENT_HAS_NO_CODE');
  } else {
    ensure(getAddress(tx.to) === op.destination.contractAddress, 'TRANSACTION_MISMATCH');
  }
  return {
    failed: false,
    receipt: {
      txHash: op.txHash, blockNumber: Number(BigInt(receipt.blockNumber)), blockHash: receipt.blockHash,
      contractAddress: op.kind === 'deploy' ? op.destination.contractAddress : undefined,
    },
  };
}

async function sendRaw(rpc, raw) {
  try { return await rpc.call('eth_sendRawTransaction', [raw]); }
  catch (error) {
    if (error instanceof GatewayError && error.code === 'RPC_REJECTED') return 'ALREADY_KNOWN_OR_REJECTED';
    throw error;
  }
}

async function reconcile(store, op, rpc, waitMs) {
  const until = Date.now() + waitMs;
  do {
    const confirmed = await confirmReceipt(rpc, op);
    if (confirmed?.failed) {
      op.state = 'failed'; store.update(op);
      return publicOp(op, 'TRANSACTION_REVERTED');
    }
    if (confirmed?.receipt) {
      op.receipt = confirmed.receipt; op.state = 'confirmed'; store.update(op);
      return publicOp(op);
    }
    if (Date.now() < until) await sleep(Math.min(250, until - Date.now()));
  } while (Date.now() < until);
  const nonce = Number(await rpcQuantity(rpc, 'eth_getTransactionCount', [op.sender, 'latest']));
  if (nonce > op.nonce) {
    op.state = 'inconsistent'; store.update(op);
    return publicOp(op, 'NONCE_CONSUMED_WITHOUT_RECEIPT');
  }
  op.state = op.state === 'prepared' ? 'pending' : 'uncertain';
  store.update(op);
  return publicOp(op, 'RECONCILIATION_PENDING');
}

async function prepareOperation({
  store, rpc, wallet, plan, data, to, maxFee, gasPrice, owner, registrar, authorizeBeforeSign,
}) {
  return store.transaction(async () => {
    const existing = store.get(plan.key);
    if (existing) return existing;
    ensure(!store.outstanding(wallet.address, 43113), 'SIGNER_HAS_UNRESOLVED_TRANSACTION');
    const nonce = Number(await rpcQuantity(rpc, 'eth_getTransactionCount', [wallet.address, 'pending']));
    const destinationAddress = plan.kind === 'deploy' ? getCreateAddress({ from: wallet.address, nonce }) : to;
    if (plan.kind === 'deploy') {
      ensure((await rpc.call('eth_getCode', [destinationAddress, 'latest'])) === '0x', 'CREATE_ADDRESS_ALREADY_USED');
    }
    const estimate = await rpcQuantity(rpc, 'eth_estimateGas', [{ from: wallet.address, data, value: '0x0', ...(to ? { to } : {}) }]);
    const gasLimit = buffered(estimate);
    const cost = gasLimit * gasPrice;
    ensure(gasLimit > 0n && gasLimit <= 2_000_000n && cost <= maxFee, 'TEST_GAS_BUDGET_EXCEEDED');
    assertBudgetLimits({
      feeWei: cost, signer: wallet.address, owner, registrar, spent: recordedFees(store),
    });
    ensure(await rpcQuantity(rpc, 'eth_getBalance', [wallet.address, 'latest']) >= cost, 'INSUFFICIENT_TEST_AVAX');
    await rpc.checkChain(43113);
    if (authorizeBeforeSign) authorizeBeforeSign();
    const rawTransaction = await wallet.signTransaction({
      chainId: 43113, type: 0, nonce, gasLimit, gasPrice, data, value: 0, ...(to ? { to } : {}),
    });
    const op = {
      key: plan.key, fingerprint: fingerprint({ key: plan.key, data, from: wallet.address }),
      kind: plan.kind, state: 'prepared', sender: wallet.address, nonce, data, feeWei: cost.toString(),
      destination: { chainId: 43113, contractAddress: destinationAddress, rpcProfileId: INSTITUTIONAL_PROFILE },
      operationId: randomUUID(), txHash: keccak256(rawTransaction), rawTransaction,
    };
    store.insert(op);
    return op;
  });
}

async function executeStep({
  store, rpc, wallet, plan, data, to, maxFee, gasPrice, waitMs, simulateTimeoutAfterSubmit,
  owner, registrar, authorizeBeforeSign,
}) {
  let op = store.get(plan.key);
  if (op) {
    ensure(op.fingerprint === fingerprint({ key: plan.key, data, from: op.sender }), 'IDEMPOTENCY_CONFLICT');
    if (op.state === 'failed') return publicOp(op, 'TRANSACTION_REVERTED');
    if (op.state === 'confirmed') {
      const confirmed = await confirmReceipt(rpc, op);
      ensure(confirmed?.receipt, 'CONFIRMED_RECEIPT_MISSING');
      return publicOp(op);
    }
    const seen = await confirmReceipt(rpc, op);
    if (seen?.failed) {
      op.state = 'failed'; store.update(op);
      return publicOp(op, 'TRANSACTION_REVERTED');
    }
    if (seen?.receipt) {
      op.receipt = seen.receipt; op.state = 'confirmed'; store.update(op);
      return publicOp(op);
    }
    op.state = op.state === 'prepared' ? 'pending' : 'uncertain';
    store.update(op);
    return publicOp(op, 'REBROADCAST_REQUIRED');
  }
  op = await prepareOperation({
    store, rpc, wallet, plan, data, to, maxFee, gasPrice, owner, registrar, authorizeBeforeSign,
  });
  const returned = await sendRaw(rpc, op.rawTransaction);
  if (returned !== 'ALREADY_KNOWN_OR_REJECTED') ensure(returned?.toLowerCase() === op.txHash.toLowerCase(), 'BROADCAST_HASH_MISMATCH');
  if (simulateTimeoutAfterSubmit === plan.key) {
    op.state = 'uncertain'; store.update(op);
    return publicOp(op, 'SIMULATED_POST_SUBMIT_TIMEOUT');
  }
  op.state = 'submitted'; store.update(op);
  return reconcile(store, op, rpc, waitMs);
}

function assertSignedOperation(op, expected) {
  ensure(op.rawTransaction && keccak256(op.rawTransaction) === op.txHash, 'SIGNED_HASH_MISMATCH');
  const tx = Transaction.from(op.rawTransaction);
  ensure(tx.hash?.toLowerCase() === op.txHash.toLowerCase(), 'SIGNED_HASH_MISMATCH');
  ensure(Number(tx.chainId) === 43113, 'AUTHORIZATION_CHAIN_MISMATCH');
  ensure(getAddress(tx.from) === op.sender && getAddress(op.sender) === expected.sender, 'SENDER_MISMATCH');
  ensure(tx.nonce === op.nonce, 'TRANSACTION_MISMATCH');
  ensure((tx.data ?? '0x').toLowerCase() === op.data.toLowerCase(), 'TRANSACTION_MISMATCH');
  ensure((tx.data ?? '0x').toLowerCase() === expected.data.toLowerCase(), 'IDEMPOTENCY_CONFLICT');
  ensure(tx.value === 0n, 'TRANSACTION_MISMATCH');
  if (op.kind === 'deploy') {
    ensure(tx.to == null && op.destination.contractAddress === getCreateAddress({ from: op.sender, nonce: op.nonce }), 'DEPLOYMENT_MISMATCH');
  } else {
    ensure(getAddress(tx.to) === op.destination.contractAddress && getAddress(expected.to) === op.destination.contractAddress, 'TRANSACTION_MISMATCH');
  }
  ensure(op.destination.chainId === 43113, 'AUTHORIZATION_CHAIN_MISMATCH');
}

async function readAddresses(store) {
  const addresses = {};
  for (const name of FLOW_CONTRACTS.concat('DocumentRegistry')) {
    const op = store.get(`${name}.deploy`);
    if (op?.state === 'confirmed') addresses[name] = op.destination.contractAddress;
  }
  return addresses;
}

function expectedImmutables(name, addresses, config) {
  if (name === 'ParticipantRegistry') return [config.owner];
  if (name === 'HandoffRegistry' || name === 'CaseRegistry') return [addresses.ParticipantRegistry];
  if (name === 'ApprovalRegistry') return [addresses.CaseRegistry, addresses.HandoffRegistry];
  if (name === 'ManifestRegistry') return [addresses.DocumentRegistry, addresses.ApprovalRegistry];
  return [];
}

export function verifyRuntimeCode(compiled, name, onchainCode, expectedValues) {
  const expected = compiled[name].deployedBytecode.toLowerCase();
  const actual = onchainCode.toLowerCase();
  ensure(actual.startsWith('0x') && actual.length === expected.length, 'CONTRACT_CODE_MISMATCH');
  const refs = compiled[name].immutableReferences ?? {};
  const maskedExpected = expected.slice(2).split('');
  const maskedActual = actual.slice(2).split('');
  const found = [];
  for (const slots of Object.values(refs)) {
    for (const slot of slots) {
      const start = slot.start * 2;
      const length = slot.length * 2;
      const value = `0x${actual.slice(2).slice(start, start + length)}`;
      found.push(getAddress(`0x${value.slice(-40)}`));
      for (let i = 0; i < length; i++) {
        maskedExpected[start + i] = '0';
        maskedActual[start + i] = '0';
      }
    }
  }
  ensure(maskedExpected.join('') === maskedActual.join(''), 'CONTRACT_CODE_MISMATCH');
  const uniqueFound = [...new Set(found)];
  for (const value of expectedValues) ensure(uniqueFound.includes(getAddress(value)), 'IMMUTABLE_MISMATCH');
  return { codeHash: keccak256(onchainCode), immutables: uniqueFound };
}

async function validateDependencies(rpc, compiled, addresses, config) {
  const call = async (contract, abi, method, args = []) => {
    const data = new Interface(abi).encodeFunctionData(method, args);
    return new Interface(abi).decodeFunctionResult(method, await rpc.call('eth_call', [{ to: contract, data }, 'latest']));
  };
  const verified = {};
  for (const name of Object.keys(addresses)) {
    const code = await rpc.call('eth_getCode', [addresses[name], 'latest']);
    verified[name] = verifyRuntimeCode(compiled, name, code, expectedImmutables(name, addresses, config));
  }
  ensure((await call(addresses.ParticipantRegistry, compiled.ParticipantRegistry.abi, 'admin'))[0] === config.owner, 'ADMIN_MISMATCH');
  ensure((await call(addresses.HandoffRegistry, compiled.HandoffRegistry.abi, 'participants'))[0] === addresses.ParticipantRegistry, 'HANDOFF_DEPENDENCY_MISMATCH');
  ensure((await call(addresses.CaseRegistry, compiled.CaseRegistry.abi, 'participants'))[0] === addresses.ParticipantRegistry, 'CASE_DEPENDENCY_MISMATCH');
  ensure((await call(addresses.ApprovalRegistry, compiled.ApprovalRegistry.abi, 'cases'))[0] === addresses.CaseRegistry, 'APPROVAL_CASE_MISMATCH');
  ensure((await call(addresses.ApprovalRegistry, compiled.ApprovalRegistry.abi, 'handoffs'))[0] === addresses.HandoffRegistry, 'APPROVAL_HANDOFF_MISMATCH');
  ensure((await call(addresses.ManifestRegistry, compiled.ManifestRegistry.abi, 'documents'))[0] === addresses.DocumentRegistry, 'MANIFEST_DOCUMENT_MISMATCH');
  ensure((await call(addresses.ManifestRegistry, compiled.ManifestRegistry.abi, 'approvals'))[0] === addresses.ApprovalRegistry, 'MANIFEST_APPROVAL_MISMATCH');
  ensure((await call(addresses.DocumentRegistry, compiled.DocumentRegistry.abi, 'registrar'))[0] === config.registrar, 'REGISTRAR_MISMATCH');
  ensure((await call(addresses.DocumentRegistry, compiled.DocumentRegistry.abi, 'VERSION'))[0] === '1.0.0', 'CONTRACT_VERSION_MISMATCH');
  for (const [role, organization] of Object.entries(ROLE_ORGANIZATION)) {
    ensure((await call(addresses.ParticipantRegistry, compiled.ParticipantRegistry.abi, 'organizations', [config.organizations[organization]]))[0] === true, 'ORGANIZATION_MISSING');
    ensure((await call(addresses.ParticipantRegistry, compiled.ParticipantRegistry.abi, 'hasRole', [
      config.organizations[organization], config.roles[role], ROLE_INDEX[role],
    ]))[0] === true, `ROLE_MISSING_${role}`);
  }
  return verified;
}

function gatewayDescriptor(store, verified, registrar) {
  const op = store.get('DocumentRegistry.deploy');
  ensure(op?.state === 'confirmed' && op.receipt, 'DOCUMENT_REGISTRY_RECEIPT_REQUIRED');
  return {
    schemaVersion: '1.0.0', kind: 'deploy', state: 'confirmed', operationId: op.operationId,
    destination: {
      deploymentId: store.meta('deploymentId'), chainId: 43113,
      contractAddress: op.destination.contractAddress, contractVersion: '1.0.0', abiVersion: '1.0.0',
      codeHash: verified.DocumentRegistry.codeHash, rpcProfileId: INSTITUTIONAL_PROFILE,
    },
    txHash: op.txHash, registrar, receipt: op.receipt, activated: false,
  };
}

function openJournal(rpcConfig, planHash, compiled) {
  const journalPath = rpcConfig.journal ?? '.fojasia/fuji-institutional/operations.sqlite';
  return new InstitutionalJournal(journalPath, journalBinding(rpcConfig, planHash, compiled, randomUUID()));
}

export async function deployInstitutional({
  catalog, publicConfig, env = process.env, allowAnvil = false,
  readOwnerPassword = readOwnerPasswordInteractive, simulateTimeoutAfterSubmit,
}) {
  const validated = validatePublicPlan(publicConfig);
  ensure(validated.rolesComplete, 'ROLE_ADDRESSES_PENDING');
  const rpcConfig = institutionalProfile(catalog, env);
  if (rpcConfig.rpcKind === 'anvil-loopback') ensure(allowAnvil, 'ANVIL_RPC_REJECTED_FOR_FUJI');
  const compiled = compileInstitutional();
  const planHash = canonicalPlanHash(publicConfig);
  assertFujiWriteAllowed(rpcConfig, env, {
    commit: currentCommit(), planHash, artifactHash: artifactHash(compiled),
    owner: validated.owner, registrar: validated.registrar,
  });
  const preview = await preflight({ catalog, publicConfig, env, allowAnvil });
  ensure(preview.custody.owner.configured && preview.custody.registrar.configured, 'CUSTODY_REQUIRED');
  const blockers = preview.pending.filter(item => item !== 'PENDING_CTO_AUTHORIZATION');
  ensure(blockers.length === 0, blockers[0] ?? 'DEPLOYMENT_NOT_READY');
  ensure(preview.plan.length === PLAN.length && PLAN.length === 15, 'UNAUTHORIZED_OPERATION');
  ensure(preview.budget.transactions === 15, 'UNAUTHORIZED_OPERATION');
  const rpc = new Rpc(rpcConfig);
  await inspectNetwork(rpc, rpcConfig);
  const store = openJournal(rpcConfig, planHash, compiled);
  const wallets = {};
  const steps = [];
  const authExpected = {
    commit: currentCommit(), planHash, artifactHash: artifactHash(compiled),
    owner: validated.owner, registrar: validated.registrar,
  };
  try {
    const maxFee = parseEther(BUDGET_LIMITS.maxTransactionFeeAvax);
    const recorded = PLAN.map(step => store.get(step.key));
    const allConfirmed = recorded.every(op => op?.state === 'confirmed');
    const unresolved = recorded.find(op => op && !['confirmed', 'failed'].includes(op.state));
    let unlocked = false;
    const unlockRequiredSigners = async () => {
      if (unlocked || allConfirmed) return;
      const needed = new Set(PLAN.filter(step => !store.get(step.key)).map(step => step.signer));
      if (needed.has('owner')) wallets.owner = await unlockOwner(env, validated.owner, readOwnerPassword);
      if (needed.has('registrar')) wallets.registrar = await unlockRegistrar(env, validated.registrar);
      unlocked = true;
    };
    if (!allConfirmed && !unresolved) await unlockRequiredSigners();
    for (const plan of PLAN) {
      ensure(AUTHORIZED_OPERATIONS.includes(plan.key), 'UNAUTHORIZED_OPERATION');
      if (!store.get(plan.key)) await unlockRequiredSigners();
      const existing = store.get(plan.key);
      const addresses = await readAddresses(store);
      if (plan.key === 'CaseRegistry.setFinalizer') {
        for (const name of FLOW_CONTRACTS.concat('DocumentRegistry')) {
          ensure(addresses[name], 'DEPENDENCY_NOT_CONFIRMED');
          ensure((await rpc.call('eth_getCode', [addresses[name], 'latest'])) !== '0x', 'FINALIZER_HAS_NO_CODE');
        }
        await validateDependencies(rpc, compiled, addresses, validated);
      }
      let data;
      let to;
      if (plan.kind === 'deploy') data = constructorData(compiled, plan.contract, deployArgs(plan.contract, addresses, validated));
      else {
        to = addresses[plan.contract];
        ensure(to, 'DEPENDENCY_NOT_CONFIRMED');
        data = callData(compiled, plan.contract, plan.method, callArgs(plan, addresses, validated));
      }
      const gasPrice = await rpcQuantity(rpc, 'eth_gasPrice');
      const wallet = wallets[plan.signer] ?? { address: existing?.sender ?? validated[plan.signer] };
      const result = existing?.state === 'confirmed'
        ? publicOp(existing)
        : await executeStep({
          store, rpc, wallet, plan, data, to, maxFee, gasPrice,
          waitMs: rpcConfig.waitMs, simulateTimeoutAfterSubmit,
          owner: validated.owner, registrar: validated.registrar,
          authorizeBeforeSign: () => refreshAuthorization(rpcConfig, env, authExpected),
        });
      if (existing?.state === 'confirmed') {
        const confirmed = await confirmReceipt(rpc, existing);
        ensure(confirmed?.receipt, 'CONFIRMED_RECEIPT_MISSING');
      }
      steps.push(result);
      if (result.state !== 'confirmed') {
        return publicDescriptorSafe({
          status: 'incomplete', gate: rpcConfig.rpcKind === 'fuji-https' ? 'AUTHORIZED' : 'ANVIL',
          reason: result.reason, steps, previewBudget: preview.budget, planHash,
          signed: false, broadcast: result.reason === 'SIMULATED_POST_SUBMIT_TIMEOUT',
        });
      }
    }
    const addresses = await readAddresses(store);
    const verified = await validateDependencies(rpc, compiled, addresses, validated);
    const finalizer = new Interface(compiled.CaseRegistry.abi).decodeFunctionResult(
      'finalizer',
      await rpc.call('eth_call', [{
        to: addresses.CaseRegistry,
        data: new Interface(compiled.CaseRegistry.abi).encodeFunctionData('finalizer'),
      }, 'latest']),
    )[0];
    ensure(getAddress(finalizer) === addresses.ManifestRegistry, 'FINALIZER_MISMATCH');
    return publicDescriptorSafe({
      status: 'ok', schemaVersion: '1.0.0', flowId: 'FJ-0001',
      environment: rpcConfig.rpcKind === 'fuji-https' ? 'fuji-c-chain' : 'anvil',
      chainId: 43113, profileId: INSTITUTIONAL_PROFILE, activeProfileUnchanged: catalog.activeProfile,
      planHash, deploymentId: store.meta('deploymentId'),
      owner: validated.owner, registrar: validated.registrar,
      historicalDocumentRegistry: validated.historical,
      organizations: validated.organizations, roles: validated.roles,
      contracts: Object.fromEntries(Object.entries(addresses).map(([name, contractAddress]) => [name, {
        address: contractAddress, abi: compiled[name].abi, codeHash: verified[name].codeHash,
      }])),
      documentRegistry: gatewayDescriptor(store, verified, validated.registrar),
      finalizer: { caseRegistry: addresses.CaseRegistry, manifestRegistry: addresses.ManifestRegistry, configuredOnce: true },
      steps,
    });
  } finally {
    store.close();
  }
}

export async function resumeInstitutional({
  catalog, publicConfig, env = process.env, allowAnvil = false,
}) {
  const validated = validatePublicPlan(publicConfig);
  const rpcConfig = institutionalProfile(catalog, env);
  if (rpcConfig.rpcKind === 'anvil-loopback') ensure(allowAnvil, 'ANVIL_RPC_REJECTED_FOR_FUJI');
  const rpc = new Rpc(rpcConfig);
  await inspectNetwork(rpc, rpcConfig);
  const planHash = canonicalPlanHash(publicConfig);
  const compiled = compileInstitutional();
  const store = openJournal(rpcConfig, planHash, compiled);
  try {
    const operations = store.list();
    ensure(operations.length > 0, 'RESUME_STATE_REQUIRED');
    const steps = [];
    for (const op of operations) {
      ensure(AUTHORIZED_OPERATIONS.includes(op.key), 'UNAUTHORIZED_OPERATION');
      ensure(op.sender === (PLAN.find(step => step.key === op.key)?.signer === 'owner' ? validated.owner : validated.registrar), 'SENDER_MISMATCH');
      ensure(keccak256(op.rawTransaction) === op.txHash, 'SIGNED_HASH_MISMATCH');
      if (op.kind === 'deploy') {
        ensure(op.destination.contractAddress === getCreateAddress({ from: op.sender, nonce: op.nonce }), 'DEPLOYMENT_MISMATCH');
      }
      const confirmed = await confirmReceipt(rpc, op);
      if (op.state === 'confirmed') {
        ensure(confirmed?.receipt, 'CONFIRMED_RECEIPT_MISSING');
        ensure(confirmed.receipt.blockHash === op.receipt?.blockHash, 'RECEIPT_MISMATCH');
        if (op.kind === 'deploy') {
          ensure((await rpc.call('eth_getCode', [op.destination.contractAddress, 'latest'])) !== '0x', 'DEPLOYMENT_HAS_NO_CODE');
        }
        steps.push(publicOp(op));
        continue;
      }
      if (confirmed?.failed) {
        op.state = 'failed'; store.update(op);
        steps.push(publicOp(op, 'TRANSACTION_REVERTED'));
        continue;
      }
      if (confirmed?.receipt) {
        op.receipt = confirmed.receipt; op.state = 'confirmed'; store.update(op);
        steps.push(publicOp(op));
        continue;
      }
      const nonce = Number(await rpcQuantity(rpc, 'eth_getTransactionCount', [op.sender, 'latest']));
      if (nonce > op.nonce) {
        op.state = 'inconsistent'; store.update(op);
        steps.push(publicOp(op, 'NONCE_CONSUMED_WITHOUT_RECEIPT'));
        continue;
      }
      op.state = op.state === 'prepared' ? 'pending' : 'uncertain';
      store.update(op);
      steps.push(publicOp(op, confirmed === undefined ? 'RECEIPT_ABSENT' : 'RECONCILIATION_PENDING'));
    }
    const confirmedCount = steps.filter(step => step.state === 'confirmed').length;
    return publicDescriptorSafe({
      status: confirmedCount === PLAN.length ? 'ok' : 'incomplete',
      mode: 'resume', signed: false, broadcast: false, unlocked: false,
      planHash, confirmed: confirmedCount, pending: steps.filter(step => step.state !== 'confirmed' && step.state !== 'failed'),
      failed: steps.filter(step => step.state === 'failed' || step.state === 'inconsistent'),
      steps,
    });
  } finally {
    store.close();
  }
}

export async function rebroadcastInstitutional({
  catalog, publicConfig, env = process.env, allowAnvil = false, authorizeRebroadcast = false,
}) {
  ensure(authorizeRebroadcast === true, 'REBROADCAST_AUTHORIZATION_REQUIRED');
  const validated = validatePublicPlan(publicConfig);
  const rpcConfig = institutionalProfile(catalog, env);
  if (rpcConfig.rpcKind === 'anvil-loopback') ensure(allowAnvil, 'ANVIL_RPC_REJECTED_FOR_FUJI');
  const compiled = compileInstitutional();
  const planHash = canonicalPlanHash(publicConfig);
  const authExpected = {
    commit: currentCommit(), planHash, artifactHash: artifactHash(compiled),
    owner: validated.owner, registrar: validated.registrar,
  };
  if (rpcConfig.rpcKind === 'fuji-https') assertFujiWriteAllowed(rpcConfig, env, authExpected);
  const rpc = new Rpc(rpcConfig);
  await inspectNetwork(rpc, rpcConfig);
  const store = openJournal(rpcConfig, planHash, compiled);
  try {
    const pending = store.list().filter(op => !['confirmed', 'failed', 'inconsistent'].includes(op.state));
    ensure(pending.length === 1, 'REBROADCAST_REQUIRES_SINGLE_PENDING');
    const op = pending[0];
    ensure(!['confirmed', 'failed', 'inconsistent'].includes(op.state), 'REBROADCAST_FORBIDDEN_STATE');
    const plan = PLAN.find(step => step.key === op.key);
    ensure(plan, 'UNAUTHORIZED_OPERATION');
    const addresses = await readAddresses(store);
    const data = plan.kind === 'deploy'
      ? constructorData(compiled, plan.contract, deployArgs(plan.contract, addresses, validated))
      : callData(compiled, plan.contract, plan.method, callArgs(plan, addresses, validated));
    const to = plan.kind === 'deploy' ? undefined : addresses[plan.contract];
    const expectedSender = plan.signer === 'owner' ? validated.owner : validated.registrar;
    assertSignedOperation(op, { sender: expectedSender, data, to });
    const feeWei = BigInt(op.feeWei ?? 0);
    assertBudgetLimits({
      feeWei, signer: op.sender, owner: validated.owner, registrar: validated.registrar,
      spent: { total: recordedFees(store).total - feeWei, bySender: {
        ...recordedFees(store).bySender,
        [op.sender]: (recordedFees(store).bySender[op.sender] ?? 0n) - feeWei,
      } },
    });
    const seen = await confirmReceipt(rpc, op);
    if (seen?.failed) {
      op.state = 'failed'; store.update(op);
      throw new GatewayError('TRANSACTION_REVERTED');
    }
    if (seen?.receipt) {
      op.receipt = seen.receipt; op.state = 'confirmed'; store.update(op);
      return publicDescriptorSafe({ status: 'ok', mode: 'rebroadcast', signed: false, broadcast: false, steps: [publicOp(op)] });
    }
    const nonce = Number(await rpcQuantity(rpc, 'eth_getTransactionCount', [op.sender, 'latest']));
    ensure(nonce <= op.nonce, 'NONCE_CONSUMED_WITHOUT_RECEIPT');
    const pendingTx = await rpc.call('eth_getTransactionByHash', [op.txHash]);
    if (pendingTx) {
      ensure(getAddress(pendingTx.from) === op.sender && Number(BigInt(pendingTx.nonce)) === op.nonce, 'TRANSACTION_MISMATCH');
    }
    refreshAuthorization(rpcConfig, env, authExpected);
    const returned = await sendRaw(rpc, op.rawTransaction);
    if (returned !== 'ALREADY_KNOWN_OR_REJECTED') ensure(returned?.toLowerCase() === op.txHash.toLowerCase(), 'BROADCAST_HASH_MISMATCH');
    op.state = 'submitted'; store.update(op);
    const result = await reconcile(store, op, rpc, rpcConfig.waitMs);
    return publicDescriptorSafe({
      status: result.state === 'confirmed' ? 'ok' : 'incomplete',
      mode: 'rebroadcast', signed: false, broadcast: true, txHash: op.txHash, steps: [result],
    });
  } finally {
    store.close();
  }
}
