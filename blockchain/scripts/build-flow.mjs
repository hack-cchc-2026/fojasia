import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import solc from 'solc';

const contracts = ['ParticipantRegistry', 'HandoffRegistry', 'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry'];

export function compileFlow() {
  const sources = Object.fromEntries([...contracts, 'DocumentRegistry'].map(name => {
    const path = `contracts/${name}.sol`;
    return [path, { content: readFileSync(path, 'utf8') }];
  }));
  const output = JSON.parse(solc.compile(JSON.stringify({
    language: 'Solidity',
    sources,
    settings: {
      optimizer: { enabled: true, runs: 200 },
      evmVersion: 'paris',
      outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object'] } },
    },
  })));
  const errors = output.errors?.filter(result => result.severity === 'error') ?? [];
  if (errors.length) throw new Error(errors.map(error => error.formattedMessage).join('\n'));

  return Object.fromEntries(contracts.map(name => {
    const artifact = output.contracts[`contracts/${name}.sol`][name];
    return [name, {
      contractName: name, abi: artifact.abi, bytecode: `0x${artifact.evm.bytecode.object}`,
      deployedBytecode: `0x${artifact.evm.deployedBytecode.object}`,
    }];
  }));
}

if (import.meta.main) {
  const outputDir = '.fojasia/flow';
  mkdirSync(outputDir, { recursive: true });
  for (const [name, artifact] of Object.entries(compileFlow())) {
    writeFileSync(`${outputDir}/${name}.json`, JSON.stringify(artifact, null, 2) + '\n');
  }
  console.log(`Five flow contracts compiled in ${outputDir}`);
}
