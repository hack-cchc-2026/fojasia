/**
 * Journal institucional aislado. No reutiliza el SQLite histórico del gateway.
 * El lock exclusivo se adquiere antes de abrir o modificar SQLite.
 * Un lock abandonado solo se recupera de forma explícita y si el PID ya no existe.
 */
import { DatabaseSync } from 'node:sqlite';
import {
  chmodSync, closeSync, constants, existsSync, lstatSync, mkdirSync, openSync,
  readFileSync, unlinkSync, writeFileSync,
} from 'node:fs';
import { basename, dirname, resolve, sep } from 'node:path';
import { randomUUID } from 'node:crypto';
import { GatewayError, ensure } from './common.mjs';

const HISTORICAL_JOURNAL = `${sep}.fojasia${sep}gateway.sqlite`;

function pidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try { process.kill(pid, 0); return true; }
  catch (error) { return error.code === 'EPERM'; }
}

function assertNoSymlink(path, code) {
  let stat;
  try { stat = lstatSync(path); }
  catch (error) {
    if (error.code === 'ENOENT') return;
    throw error;
  }
  ensure(!stat.isSymbolicLink(), code);
}

function assertSafePath(path, { directory = false } = {}) {
  ensure(typeof path === 'string' && path.length > 0, 'INVALID_STATE_FILE');
  const resolved = resolve(path);
  ensure(!resolved.split(sep).includes('..'), 'UNSAFE_STATE_PATH');
  ensure(!resolved.endsWith(HISTORICAL_JOURNAL), 'HISTORICAL_JOURNAL_FORBIDDEN');
  ensure(basename(resolved) !== 'gateway.sqlite', 'HISTORICAL_JOURNAL_FORBIDDEN');
  assertNoSymlink(dirname(resolved), 'UNSAFE_STATE_PATH');
  assertNoSymlink(resolved, directory ? 'INSECURE_SECRET_DIRECTORY' : 'INVALID_STATE_FILE');
  let stat;
  try { stat = lstatSync(resolved); }
  catch (error) {
    if (error.code === 'ENOENT') return resolved;
    throw error;
  }
  ensure(!stat.isSymbolicLink(), directory ? 'INSECURE_SECRET_DIRECTORY' : 'INVALID_STATE_FILE');
  if (directory) ensure(stat.isDirectory() && (stat.mode & 0o077) === 0, 'INSECURE_SECRET_DIRECTORY');
  else ensure(stat.isFile() && (stat.mode & 0o077) === 0, 'INVALID_STATE_FILE');
  return resolved;
}

function prepareDirectory(directory) {
  if (existsSync(directory)) {
    assertNoSymlink(directory, 'UNSAFE_STATE_PATH');
    const stat = lstatSync(directory);
    ensure(stat.isDirectory() && !stat.isSymbolicLink(), 'INSECURE_SECRET_DIRECTORY');
  } else {
    const parent = dirname(directory);
    if (existsSync(parent)) assertNoSymlink(parent, 'UNSAFE_STATE_PATH');
    mkdirSync(directory, { recursive: true, mode: 0o700 });
  }
  chmodSync(directory, 0o700);
  return assertSafePath(directory, { directory: true });
}

export function recoverAbandonedLock(journalPath) {
  const lockPath = `${resolve(journalPath)}.lock`;
  ensure(existsSync(lockPath), 'JOURNAL_LOCK_ABSENT');
  assertNoSymlink(lockPath, 'INVALID_STATE_FILE');
  let meta;
  try { meta = JSON.parse(readFileSync(lockPath, 'utf8')); }
  catch { throw new GatewayError('JOURNAL_LOCK_UNREADABLE'); }
  ensure(!pidAlive(meta.pid), 'JOURNAL_LOCK_OWNER_ALIVE');
  unlinkSync(lockPath);
  return { recovered: true, pid: meta.pid };
}

export class InstitutionalJournal {
  constructor(path, binding = {}) {
    this.path = resolve(path);
    this.lockPath = `${this.path}.lock`;
    this.lockToken = randomUUID();
    this.lockFd = undefined;
    this.db = undefined;
    const directory = dirname(this.path);
    prepareDirectory(directory);
    assertNoSymlink(this.path, 'INVALID_STATE_FILE');
    this.lock();
    try {
      try {
        closeSync(openSync(this.path, constants.O_CREAT | constants.O_EXCL | constants.O_WRONLY | constants.O_NOFOLLOW, 0o600));
      } catch (error) {
        if (error.code !== 'EEXIST') throw error;
      }
      assertSafePath(this.path);
      chmodSync(this.path, 0o600);
      this.db = new DatabaseSync(this.path);
      this.db.exec(`PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS operation (
          key TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
          sender TEXT NOT NULL, chain_id INTEGER NOT NULL, nonce INTEGER NOT NULL,
          payload TEXT NOT NULL, UNIQUE(sender, chain_id, nonce)
        );`);
      if (binding.planHash) this.bindContext(binding);
    } catch (error) {
      this.close();
      throw error;
    }
  }

  lock() {
    if (this.lockFd != null) return;
    try {
      this.lockFd = openSync(this.lockPath, constants.O_CREAT | constants.O_EXCL | constants.O_WRONLY | constants.O_NOFOLLOW, 0o600);
    } catch (error) {
      if (error.code === 'EEXIST') throw new GatewayError('JOURNAL_LOCKED');
      throw error;
    }
    writeFileSync(this.lockFd, JSON.stringify({
      token: this.lockToken, pid: process.pid, createdAt: new Date().toISOString(),
    }));
  }

  ownsLock() {
    if (this.lockFd == null || !existsSync(this.lockPath)) return false;
    try {
      const meta = JSON.parse(readFileSync(this.lockPath, 'utf8'));
      return meta.token === this.lockToken && meta.pid === process.pid;
    } catch {
      return false;
    }
  }

  unlock() {
    if (this.lockFd == null) throw new GatewayError('JOURNAL_LOCK_NOT_OWNER');
    ensure(this.ownsLock(), 'JOURNAL_LOCK_NOT_OWNER');
    closeSync(this.lockFd);
    this.lockFd = undefined;
    unlinkSync(this.lockPath);
  }

  meta(key) {
    return this.db.prepare('SELECT value FROM meta WHERE key=?').get(key)?.value;
  }

  setMeta(key, value) {
    this.db.prepare('INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value')
      .run(key, value);
  }

  bindContext(binding) {
    const fields = {
      environment: binding.environment,
      planHash: binding.planHash,
      artifactHash: binding.artifactHash,
      chainId: binding.chainId != null ? String(binding.chainId) : undefined,
      network: binding.network,
      rpcProfileId: binding.rpcProfileId,
    };
    for (const [key, value] of Object.entries(fields)) {
      if (value == null) continue;
      const existing = this.meta(key);
      if (existing) {
        const code = key === 'planHash' ? 'JOURNAL_PLAN_MISMATCH'
          : key === 'environment' ? 'JOURNAL_ENVIRONMENT_MISMATCH'
            : 'JOURNAL_CONTEXT_MISMATCH';
        ensure(existing === String(value), code);
      } else {
        this.setMeta(key, String(value));
      }
    }
    if (binding.deploymentId && !this.meta('deploymentId')) this.setMeta('deploymentId', binding.deploymentId);
    if (binding.planHash) ensure(this.meta('planHash') === binding.planHash, 'JOURNAL_PLAN_MISMATCH');
  }

  bindPlan(planHash, deploymentId) {
    this.bindContext({ planHash, deploymentId });
  }

  get(key) {
    const row = this.db.prepare('SELECT payload FROM operation WHERE key=?').get(key);
    return row ? JSON.parse(row.payload) : undefined;
  }

  list() {
    return this.db.prepare('SELECT payload FROM operation ORDER BY nonce, key').all().map(row => JSON.parse(row.payload));
  }

  insert(op) {
    this.db.prepare('INSERT INTO operation VALUES (?, ?, ?, ?, ?, ?, ?)')
      .run(op.key, op.fingerprint, op.state, op.sender, op.destination.chainId, op.nonce, JSON.stringify(op));
  }

  update(op) {
    this.db.prepare('UPDATE operation SET state=?, payload=? WHERE key=?').run(op.state, JSON.stringify(op), op.key);
  }

  outstanding(sender, chainId) {
    return this.db.prepare("SELECT key FROM operation WHERE sender=? AND chain_id=? AND state NOT IN ('confirmed', 'failed')")
      .get(sender, chainId);
  }

  async transaction(work) {
    this.db.exec('BEGIN IMMEDIATE');
    try { const result = await work(); this.db.exec('COMMIT'); return result; }
    catch (error) { this.db.exec('ROLLBACK'); throw error; }
  }

  close() {
    if (this.lockFd != null) {
      try { this.unlock(); } catch { /* only owner may release; ignore foreign close */ }
    }
    if (this.db) {
      this.db.close();
      this.db = undefined;
    }
  }
}
