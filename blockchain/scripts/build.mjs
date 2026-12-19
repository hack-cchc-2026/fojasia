import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import solc from 'solc';

const source = 'contracts/DocumentRegistry.sol';
const settings = {
  optimizer: { enabled: true, runs: 200 },
  evmVersion: 'paris',
  outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object'] } },
};
const output = JSON.parse(solc.compile(JSON.stringify({
  language: 'Solidity', sources: { [source]: { content: readFileSync(source, 'utf8') } }, settings,
})));
if (output.errors?.some(e => e.severity === 'error')) throw new Error('Solidity compilation failed');
const compiled = output.contracts[source].DocumentRegistry;
const artifact = {
  contractName: 'DocumentRegistry', contractVersion: '1.0.0', compilerVersion: solc.version(),
  evmVersion: settings.evmVersion, optimizer: settings.optimizer, abi: compiled.abi,
  bytecode: '0x' + compiled.evm.bytecode.object,
  deployedBytecode: '0x' + compiled.evm.deployedBytecode.object,
};
mkdirSync('artifacts', { recursive: true });
writeFileSync('artifacts/DocumentRegistry.json', JSON.stringify(artifact, null, 2) + '\n');
console.log('DocumentRegistry 1.0.0 compiled (Solidity 0.8.30 / Paris)');
