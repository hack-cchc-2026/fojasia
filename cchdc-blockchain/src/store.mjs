import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, openSync, closeSync, chmodSync, lstatSync } from 'node:fs';
import { dirname } from 'node:path';
import { ensure } from './common.mjs';

export class Store {
  constructor(path) {
    mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
    try { closeSync(openSync(path, 'wx', 0o600)); }
    catch (error) { if (error.code !== 'EEXIST') throw error; }
    ensure(lstatSync(path).isFile() && !lstatSync(path).isSymbolicLink(), 'INVALID_STATE_FILE');
    chmodSync(path, 0o600);
    this.db = new DatabaseSync(path);
    this.db.exec(`PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS operation (
        key TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL,
        sender TEXT NOT NULL, chain_id INTEGER NOT NULL, nonce INTEGER NOT NULL,
        payload TEXT NOT NULL, UNIQUE(sender, chain_id, nonce)
      );`);
  }
  get(key) {
    const row = this.db.prepare('SELECT payload FROM operation WHERE key=?').get(key);
    return row ? JSON.parse(row.payload) : undefined;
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
  close() { this.db.close(); }
}
