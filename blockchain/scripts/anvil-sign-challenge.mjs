/**
 * Firma un desafío de vinculación con una wallet sintética de Anvil.
 * No acepta RPC remoto ni wallets institucionales.
 */
import { JsonRpcProvider } from 'ethers';
import { ensure, jsonFile } from '../src/common.mjs';

const fixture = jsonFile(process.argv[2]);
const role = process.argv[3];
const message = process.argv[4];
const rpcUrl = fixture.profiles.profiles['fuji-fojasia-institutional'].rpcUrl;
ensure(['127.0.0.1', '[::1]'].includes(new URL(rpcUrl).hostname), 'ANVIL_LOOPBACK_REQUIRED');
const index = { admin: 0, requester: 1, source: 2, receiver: 3, reviewer: 4, verifier: 5, registrar: 6 }[role];
ensure(Number.isInteger(index), 'UNKNOWN_ROLE');
const provider = new JsonRpcProvider(rpcUrl, 43113, { staticNetwork: true });
const signer = await provider.getSigner(index);
console.log(await signer.signMessage(message));
provider.destroy();
