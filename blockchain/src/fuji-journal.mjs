/**
 * Journal institucional aislado. No reutiliza el SQLite histórico del gateway.
 */
import { DatabaseSync } from 'node:sqlite';
import {
  chmodSync, closeSync, constants, existsSync, lstatSync, mkdirSync, openSync, unlinkSync,
} from 'node:fs';
import { basename, dirname, resolve, sep } from 'node:path';
import { GatewayError, ensure } from './common.mjs';

const HISTORICAL_JOURNAL = `${sep}.fojasia${sep}gateway.sqlite`;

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

export class InstitutionalJournal {
  constructor(path, { planHash, deploymentId } = {}) {
    this.path = resolve(path);
    this.lockPath = `${this.path}.lock`;
    const directory = dirname(this.path);
    mkdirSync(directory, { recursive: true, mode: 0o700 });
    chmodSync(directory, 0o700);
    assertSafePath(directory, { directory: true });
    try {
      closeSync(openSync(this.path, constants.O_CREAT | constants.O_EXCL | constants.O_WRONLY | constants.O_NOFOLLOW, 0o600));
    } catch (error) {
      if (error.code !== 'EEXIST') throw error;
    }
    assertSafePath(this.path);
    chmodSync(this.path, 0o600);
    this.lockFd = undefined;
    this.db = new DatabaseSync(this.path);
    this.db.exec(`PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS operation (
        key TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
        sender TEXT NOT NULL, chain_id INTEGER NOT NULL, nonce INTEGER NOT NULL,
        payload TEXT NOT NULL, UNIQUE(sender, chain_id, nonce)
      );`);
    if (planHash) this.bindPlan(planHash, deploymentId);
  }

  lock() {
    try {
      this.lockFd = openSync(this.lockPath, constants.O_CREAT | constants.O_EXCL | constants.O_WRONLY | constants.O_NOFOLLOW, 0o600);
    } catch (error) {
      if (error.code === 'EEXIST') throw new GatewayError('JOURNAL_LOCKED');
      throw error;
    }
  }

  unlock() {
    if (this.lockFd != null) {
      closeSync(this.lockFd);
      this.lockFd = undefined;
    }
    if (existsSync(this.lockPath)) {
      try { unlinkSync(this.lockPath); } catch { /* lock already released */ }
    }
  }

  meta(key) {
    return this.db.prepare('SELECT value FROM meta WHERE key=?').get(key)?.value;
  }

  setMeta(key, value) {
    this.db.prepare('INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value')
      .run(key, value);
  }

  bindPlan(planHash, deploymentId) {
    const existing = this.meta('planHash');
    if (existing) ensure(existing === planHash, 'JOURNAL_PLAN_MISMATCH');
    else this.setMeta('planHash', planHash);
    if (deploymentId && !this.meta('deploymentId')) this.setMeta('deploymentId', deploymentId);
    ensure(this.meta('planHash') === planHash, 'JOURNAL_PLAN_MISMATCH');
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
    this.unlock();
    this.db.close();
  }
}
