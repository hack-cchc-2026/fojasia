import { ensure, GatewayError, abi, artifact, address } from './common.mjs';

export class Rpc {
  constructor(config) { this.config = config; this.id = 0; }
  async call(method, params = []) {
    const id = ++this.id;
    try {
      const response = await fetch(this.config.url, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', id, method, params }),
        signal: AbortSignal.timeout(this.config.timeoutMs), redirect: 'error',
      });
      ensure(response.ok, 'RPC_HTTP_ERROR');
      const result = await response.json();
      ensure(result.id === id && !result.error && Object.hasOwn(result, 'result'), 'RPC_REJECTED');
      return result.result;
    } catch (error) {
      if (error instanceof GatewayError) throw error;
      // Never print RPC error objects: they may contain URLs, tokens or raw transactions.
      throw new GatewayError(error.name === 'TimeoutError' ? 'RPC_TIMEOUT' : 'RPC_UNAVAILABLE');
    }
  }
  async checkChain(expected = this.config.chainId) {
    const value = await this.call('eth_chainId');
    ensure(typeof value === 'string' && /^0x[0-9a-f]+$/i.test(value), 'INVALID_CHAIN_RESPONSE');
    ensure(BigInt(value) === BigInt(expected), 'WRONG_CHAIN');
    return expected;
  }
  async read(contract, method, args = [], block = 'latest') {
    const result = await this.call('eth_call', [{ to: contract, data: abi.encodeFunctionData(method, args) }, block]);
    try { return abi.decodeFunctionResult(method, result); }
    catch { throw new GatewayError('CONTRACT_RESPONSE_MISMATCH'); }
  }
  async contract(contractAddress) {
    const contract = address(contractAddress);
    const code = await this.call('eth_getCode', [contract, 'latest']);
    ensure(code?.toLowerCase() === artifact.deployedBytecode.toLowerCase(), 'CONTRACT_CODE_MISMATCH');
    ensure((await this.read(contract, 'VERSION'))[0] === artifact.contractVersion, 'CONTRACT_VERSION_MISMATCH');
    return address((await this.read(contract, 'registrar'))[0]);
  }
}
