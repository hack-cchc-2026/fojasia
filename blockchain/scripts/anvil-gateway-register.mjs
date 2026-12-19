/**
 * Registro institucional de prueba en Anvil mediante el gateway.
 * Usa únicamente la wallet sintética de Anvil. No escribe en Fuji.
 */
import { mkdtempSync, writeFileSync, chmodSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { HDNodeWallet } from 'ethers';
import { ensure, jsonFile, writeJson } from '../src/common.mjs';
import { Store } from '../src/store.mjs';
import { writeOperation } from '../src/gateway.mjs';
import { codeHash } from '../src/common.mjs';

const fixture = jsonFile(process.argv[2]);
const request = jsonFile(process.argv[3]);
const rpcUrl = fixture.profiles.profiles['fuji-fojasia-institutional'].rpcUrl;
ensure(['127.0.0.1', '[::1]'].includes(new URL(rpcUrl).hostname), 'ANVIL_LOOPBACK_REQUIRED');

const directory = mkdtempSync(join(tmpdir(), 'fojasia-anvil-gateway-'));
const wallet = HDNodeWallet.fromPhrase(
  'test test test test test test test test test test test junk',
  undefined, "m/44'/60'/0'/0/6",
);
ensure(wallet.address.toLowerCase() === fixture.deployment.registrar.toLowerCase(), 'UNAUTHORIZED_SIGNER');
const keystore = join(directory, 'registrar.json');
const password = join(directory, 'password');
writeFileSync(password, 'anvil-synthetic-only\n', { mode: 0o600 });
writeFileSync(keystore, await wallet.encrypt('anvil-synthetic-only'), { mode: 0o600 });
chmodSync(keystore, 0o600);
chmodSync(password, 0o600);

const profiles = {
  activeProfile: 'fuji-c-chain',
  profiles: {
    'fuji-c-chain': { chainId: 43113, rpcUrl, rpcTimeoutMs: 4000, confirmationTimeoutMs: 15000, maxTransactionFeeAvax: '0.01' },
  },
};
const deployment = {
  schemaVersion: '1.0.0', kind: 'deploy', state: 'confirmed',
  destination: {
    deploymentId: fixture.deployment.deploymentId, chainId: 43113,
    contractAddress: fixture.deployment.contracts.DocumentRegistry.address,
    contractVersion: '1.0.0', abiVersion: '1.0.0', codeHash, rpcProfileId: 'fuji-c-chain',
  },
};
const profilesPath = join(directory, 'profiles.json');
const deploymentPath = join(directory, 'deployment.json');
writeJson(profilesPath, profiles);
writeJson(deploymentPath, deployment);

const store = new Store(join(directory, 'gateway.sqlite'));
try {
  const result = await writeOperation({
    store, catalog: profiles, request, deployment: () => deployment,
    env: { ...process.env, FOJASIA_KEYSTORE: keystore, FOJASIA_PASSWORD_FILE: password },
  });
  console.log(JSON.stringify({
    status: result.state ?? result.status, txHash: result.txHash, operationId: result.operationId,
    registrar: result.registrar ?? wallet.address,
  }));
} finally {
  store.close();
}
