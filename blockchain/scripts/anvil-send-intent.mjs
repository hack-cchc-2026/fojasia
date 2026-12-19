/**
 * Envía una intención ya autorizada usando un signer sintético de Anvil.
 * No acepta RPC remoto ni wallets institucionales.
 */
import { JsonRpcProvider } from 'ethers';
import { ensure, jsonFile } from '../src/common.mjs';

const fixture = jsonFile(process.argv[2]);
const role = process.argv[3];
const payload = JSON.parse(process.argv[4]);
const rpcUrl = fixture.profiles.profiles['fuji-fojasia-institutional'].rpcUrl;
ensure(['127.0.0.1', '[::1]'].includes(new URL(rpcUrl).hostname), 'ANVIL_LOOPBACK_REQUIRED');
const index = { admin: 0, requester: 1, source: 2, receiver: 3, reviewer: 4, verifier: 5, registrar: 6 }[role];
ensure(Number.isInteger(index), 'UNKNOWN_ROLE');
const provider = new JsonRpcProvider(rpcUrl, 43113, { staticNetwork: true });
ensure(await provider.send('eth_chainId', []) === '0xa869', 'WRONG_CHAIN');
const signer = await provider.getSigner(index);
ensure(payload.gasPrice, 'GAS_PRICE_REQUIRED');
const tx = await signer.sendTransaction({
  to: payload.to, data: payload.data, value: 0, nonce: payload.nonce, gasLimit: payload.gasLimit,
  gasPrice: payload.gasPrice, type: 0,
});
console.log(tx.hash);
try { await tx.wait(); }
catch (error) {
  if (!error.receipt) throw error;
}
provider.destroy();
