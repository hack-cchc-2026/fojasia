import { mkdirSync, readFileSync, writeFileSync, renameSync } from 'node:fs';
import { dirname } from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { getAddress, keccak256, toUtf8Bytes, Interface } from 'ethers';

export class GatewayError extends Error {
  constructor(code) { super(code); this.code = code; }
}
export function ensure(condition, code = 'INVALID_INPUT') {
  if (!condition) throw new GatewayError(code);
}
export function jsonFile(path) {
  try { return JSON.parse(readFileSync(path, 'utf8')); }
  catch { throw new GatewayError('JSON_FILE_UNAVAILABLE'); }
}
export function writeJson(path, value) {
  mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
  const temporary = path + '.' + randomUUID() + '.tmp';
  writeFileSync(temporary, JSON.stringify(value, null, 2) + '\n', { mode: 0o600, flag: 'wx' });
  renameSync(temporary, path);
}
export const artifact = jsonFile(new URL('../artifacts/DocumentRegistry.json', import.meta.url));
export const abi = new Interface(artifact.abi);
export const codeHash = keccak256(artifact.deployedBytecode);
export function address(value) {
  try { const result = getAddress(value); ensure(!/^0x0{40}$/i.test(result)); return result; }
  catch { throw new GatewayError('INVALID_ADDRESS'); }
}
export function exactKeys(value, keys) {
  ensure(value && typeof value === 'object' && !Array.isArray(value));
  ensure(Object.keys(value).length === keys.length && keys.every(k => Object.hasOwn(value, k)));
}
export function validHash(value) { return typeof value === 'string' && /^[0-9a-f]{64}$/.test(value) && !/^0{64}$/.test(value); }
export function validateEvidence(value) {
  exactKeys(value, ['kind', 'reference', 'version', 'sha256', 'synthetic']);
  ensure(['document_version', 'manifest'].includes(value.kind));
  ensure(typeof value.reference === 'string' && /^ev-[0-9a-f]{32}$/.test(value.reference));
  ensure(Number.isSafeInteger(value.version) && value.version > 0);
  ensure(validHash(value.sha256) && value.synthetic === true, 'SYNTHETIC_EVIDENCE_REQUIRED');
  return value;
}
export function validateRequest(value) {
  exactKeys(value, ['schemaVersion', 'operationId', 'idempotencyKey', 'sourceEventId', 'scope', 'correlationId', 'evidence']);
  ensure(value.schemaVersion === '1.0.0');
  exactKeys(value.scope, ['organizationId', 'expedienteId']);
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  for (const id of [value.operationId, value.idempotencyKey, value.sourceEventId, value.correlationId, ...Object.values(value.scope)]) ensure(typeof id === 'string' && uuid.test(id));
  validateEvidence(value.evidence);
  return value;
}
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') return Object.fromEntries(Object.keys(value).sort().map(k => [k, canonical(value[k])]));
  return value;
}
export const fingerprint = value => createHash('sha256').update(JSON.stringify(canonical(value))).digest('hex');
export const referenceId = evidence => keccak256(toUtf8Bytes(`fojasia:1:${evidence.kind}:${evidence.reference}`));
export const registerData = evidence => abi.encodeFunctionData('register', [referenceId(evidence), evidence.version, '0x' + evidence.sha256]);

export function profile(catalog, id = catalog.activeProfile, env = process.env) {
  ensure(typeof id === 'string' && /^[a-z0-9-]{1,64}$/.test(id), 'PROFILE_NOT_FOUND');
  const config = catalog.profiles?.[id];
  ensure(config && Number.isSafeInteger(config.chainId) && config.chainId > 0, 'PROFILE_NOT_FOUND');
  let url;
  try { url = new URL((config.rpcEnv && env[config.rpcEnv]) || config.rpcUrl); }
  catch { throw new GatewayError('INVALID_RPC_URL'); }
  ensure(!url.username && !url.password && !url.hash, 'INVALID_RPC_URL');
  ensure(url.protocol === 'https:' || (url.protocol === 'http:' && ['127.0.0.1', '[::1]'].includes(url.hostname)), 'HTTPS_RPC_REQUIRED');
  const timeoutMs = config.rpcTimeoutMs ?? 10000;
  const waitMs = config.confirmationTimeoutMs ?? 30000;
  ensure(Number.isInteger(timeoutMs) && timeoutMs >= 50 && timeoutMs <= 30000, 'INVALID_TIMEOUT');
  ensure(Number.isInteger(waitMs) && waitMs >= 0 && waitMs <= 120000, 'INVALID_TIMEOUT');
  return { ...config, id, url: url.href, timeoutMs, waitMs };
}
