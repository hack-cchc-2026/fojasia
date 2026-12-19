/**
 * Despliegue reproducible de FJ-0001. Solo Anvil en loopback, chain ID 43113.
 * No firma ni consulta Fuji. Las claves de Anvil son de prueba y no se imprimen.
 */
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import {
  Contract, ContractFactory, HDNodeWallet, JsonRpcProvider, encryptKeystoreJson,
  keccak256, sha256, toUtf8Bytes,
} from 'ethers';
import { compileFlow } from './build-flow.mjs';
import { observeHandoff } from './observe-handoff.mjs';
import { artifact, referenceId, writeJson } from '../src/common.mjs';
import { check, verify, writeOperation } from '../src/gateway.mjs';
import { Store } from '../src/store.mjs';

const ANVIL_MNEMONIC = 'test test test test test test test test test test test junk';
const Role = { requester: 0, source: 1, receiver: 2, reviewer: 3, verifier: 4 };
const ORDER = [
  'ParticipantRegistry', 'HandoffRegistry', 'DocumentRegistry',
  'CaseRegistry', 'ApprovalRegistry', 'ManifestRegistry', 'CaseRegistry.setFinalizer',
];
const DEPENDENCIES = {
  ParticipantRegistry: [],
  HandoffRegistry: ['ParticipantRegistry'],
  DocumentRegistry: [],
  CaseRegistry: ['ParticipantRegistry'],
  ApprovalRegistry: ['CaseRegistry', 'HandoffRegistry'],
  ManifestRegistry: ['DocumentRegistry', 'ApprovalRegistry'],
};
const documentBytes = toUtf8Bytes('FJ-0001 / documento ficticio v1');
const alteredBytes = toUtf8Bytes('FJ-0001 / documento ficticio alterado');

function fail(code) {
  const error = new Error(code);
  error.code = code;
  throw error;
}
function assert(condition, code) { if (!condition) fail(code); }
function opaque(label) { return keccak256(toUtf8Bytes(`fojasia:fj0001:${label}`)); }
function account(index) {
  return HDNodeWallet.fromPhrase(ANVIL_MNEMONIC, undefined, `m/44'/60'/0'/0/${index}`);
}

async function freePort() {
  const server = createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function startAnvil() {
  const port = await freePort();
  const rpcUrl = `http://127.0.0.1:${port}`;
  const child = spawn(process.execPath, [
    'node_modules/@foundry-rs/anvil/bin.mjs', '--silent', '--host', '127.0.0.1',
    '--port', String(port), '--chain-id', '43113',
  ], { stdio: 'ignore' });
  for (let attempt = 0; attempt < 80; attempt++) {
    try {
      const response = await fetch(rpcUrl, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}',
        signal: AbortSignal.timeout(250),
      });
      if ((await response.json()).result === '0xa869') return { child, rpcUrl };
    } catch { /* arranque de Anvil */ }
    if (child.exitCode !== null) break;
    await delay(100);
  }
  child.kill('SIGTERM');
  fail('ANVIL_NOT_READY');
}

async function mined(transaction) {
  const receipt = await (await transaction).wait();
  assert(receipt.status === 1, 'TRANSACTION_REVERTED');
  return receipt;
}

function reverts(instance, method, errorName, ...args) {
  return instance[method].staticCall(...args).then(
    () => fail(`EXPECTED_REVERT_${errorName}`),
    error => assert(error.code === 'CALL_EXCEPTION' && error.revert?.name === errorName, `UNEXPECTED_REVERT_${method}`),
  );
}

function request(kind, digest, ids, version = 1) {
  return {
    schemaVersion: '1.0.0',
    operationId: crypto.randomUUID(),
    idempotencyKey: crypto.randomUUID(),
    sourceEventId: crypto.randomUUID(),
    correlationId: ids.correlationId,
    scope: { organizationId: ids.organizationId, expedienteId: ids.expedienteId },
    evidence: {
      kind, reference: 'ev-' + crypto.randomUUID().replaceAll('-', ''),
      version, sha256: digest.slice(2), synthetic: true,
    },
  };
}

async function main() {
  const compiled = compileFlow();
  const documentsArtifact = artifact;
  const outDir = '.fojasia/flow';
  mkdirSync(outDir, { recursive: true, mode: 0o700 });
  const secrets = mkdtempSync(join(tmpdir(), 'fojasia-flow-deploy-'));
  const anvil = await startAnvil();
  const provider = new JsonRpcProvider(anvil.rpcUrl, 43113, { staticNetwork: true, pollingInterval: 50, cacheTimeout: -1 });
  const store = new Store(join(secrets, 'operations.sqlite'));
  const steps = [];

  try {
    const chainId = Number(BigInt(await provider.send('eth_chainId', [])));
    assert(chainId === 43113, 'WRONG_CHAIN');
    assert(new URL(anvil.rpcUrl).hostname === '127.0.0.1', 'ANVIL_LOOPBACK_REQUIRED');

    const registrarWallet = account(6);
    const wallets = {
      admin: await provider.getSigner(0), requester: await provider.getSigner(1), source: await provider.getSigner(2),
      receiver: await provider.getSigner(3), reviewer: await provider.getSigner(4), verifier: await provider.getSigner(5),
    };
    const roleAddresses = ['requester', 'source', 'receiver', 'reviewer', 'verifier'].map(role => wallets[role].address);
    assert(new Set(roleAddresses).size === 5, 'ROLE_ADDRESSES_NOT_DISTINCT');
    assert(!roleAddresses.includes(wallets.admin.address), 'ADMIN_MUST_NOT_HOLD_A_PARTICIPANT_ROLE');
    assert(wallets.admin.address === account(0).address && registrarWallet.address === (await provider.getSigner(6)).address, 'ANVIL_ACCOUNT_MISMATCH');

    const password = 'anvil-flow-local';
    const keyFile = join(secrets, 'signer.json');
    const passwordFile = join(secrets, 'password');
    writeFileSync(keyFile, await encryptKeystoreJson(
      { address: registrarWallet.address, privateKey: registrarWallet.privateKey }, password,
      { scrypt: { N: 1024, r: 8, p: 1 } },
    ), { mode: 0o600 });
    writeFileSync(passwordFile, password, { mode: 0o600 });
    const env = { FOJASIA_KEYSTORE: keyFile, FOJASIA_PASSWORD_FILE: passwordFile };
    const catalog = { activeProfile: 'local-anvil', profiles: {
      'local-anvil': { chainId: 43113, rpcUrl: anvil.rpcUrl, rpcTimeoutMs: 2000, confirmationTimeoutMs: 5000 },
    } };

    const admin = wallets.admin;
    const signers = wallets;

    async function deploy(name, args) {
      const { abi, bytecode } = compiled[name];
      const instance = await new ContractFactory(abi, bytecode, admin).deploy(...args);
      const deployed = await instance.waitForDeployment();
      const receipt = await deployed.deploymentTransaction().wait();
      steps.push({
        step: name, address: await deployed.getAddress(), txHash: receipt.hash,
        blockNumber: receipt.blockNumber, deployer: admin.address,
      });
      return deployed;
    }

    const participants = await deploy('ParticipantRegistry', [admin.address]);
    const organizations = {
      requester: opaque('org:requester'), source: opaque('org:source'), recipient: opaque('org:recipient'),
    };
    for (const id of Object.values(organizations)) await mined(participants.addOrganization(id));
    const rolePlan = [
      ['requester', organizations.requester, signers.requester.address],
      ['source', organizations.source, signers.source.address],
      ['receiver', organizations.recipient, signers.receiver.address],
      ['reviewer', organizations.recipient, signers.reviewer.address],
      ['verifier', organizations.recipient, signers.verifier.address],
    ];
    for (const [role, organization, address] of rolePlan) {
      await mined(participants.setRole(organization, address, Role[role], true));
    }

    const handoffs = await deploy('HandoffRegistry', [await participants.getAddress()]);
    const documentsDeployment = await writeOperation({ store, catalog, env });
    assert(documentsDeployment.state === 'confirmed', documentsDeployment.reason ?? 'DOCUMENT_REGISTRY_DEPLOY_FAILED');
    steps.push({
      step: 'DocumentRegistry', address: documentsDeployment.destination.contractAddress,
      txHash: documentsDeployment.txHash, blockNumber: documentsDeployment.receipt.blockNumber,
      deployer: registrarWallet.address,
    });
    const documents = new Contract(documentsDeployment.destination.contractAddress, documentsArtifact.abi, signers.verifier);

    const cases = await deploy('CaseRegistry', [await participants.getAddress()]);
    const approvals = await deploy('ApprovalRegistry', [await cases.getAddress(), await handoffs.getAddress()]);
    const manifests = await deploy('ManifestRegistry', [await documents.getAddress(), await approvals.getAddress()]);

    assert(await cases.finalizer() === '0x0000000000000000000000000000000000000000', 'FINALIZER_ALREADY_SET');
    await reverts(cases, 'setFinalizer', 'InvalidFinalizer', admin.address);
    const manifestAddress = await manifests.getAddress();
    assert((await provider.getCode(manifestAddress)).length > 2, 'FINALIZER_HAS_NO_CODE');
    const finalizerReceipt = await mined(cases.setFinalizer(manifestAddress));
    steps.push({
      step: 'CaseRegistry.setFinalizer', address: manifestAddress, txHash: finalizerReceipt.hash,
      blockNumber: finalizerReceipt.blockNumber, deployer: admin.address,
    });

    assert(steps.map(item => item.step).join() === ORDER.join(), 'DEPLOYMENT_ORDER_MISMATCH');
    for (let index = 1; index < steps.length; index++) {
      assert(steps[index].blockNumber >= steps[index - 1].blockNumber, 'DEPLOYMENT_ORDER_MISMATCH');
    }

    const addresses = Object.fromEntries(steps.filter(item => item.step !== 'CaseRegistry.setFinalizer').map(item => [item.step, item.address]));
    assert(await participants.admin() === admin.address, 'ADMIN_MISMATCH');
    assert(await handoffs.participants() === addresses.ParticipantRegistry, 'HANDOFF_DEPENDENCY_MISMATCH');
    assert(await cases.participants() === addresses.ParticipantRegistry, 'CASE_DEPENDENCY_MISMATCH');
    assert(await approvals.cases() === addresses.CaseRegistry, 'APPROVAL_CASE_MISMATCH');
    assert(await approvals.handoffs() === addresses.HandoffRegistry, 'APPROVAL_HANDOFF_MISMATCH');
    assert(await manifests.documents() === addresses.DocumentRegistry, 'MANIFEST_DOCUMENT_MISMATCH');
    assert(await manifests.approvals() === addresses.ApprovalRegistry, 'MANIFEST_APPROVAL_MISMATCH');
    assert(await cases.finalizer() === addresses.ManifestRegistry, 'FINALIZER_MISMATCH');
    await reverts(cases, 'setFinalizer', 'InvalidFinalizer', manifestAddress);

    for (const [role, organization, address] of rolePlan) {
      assert(await participants.hasRole(organization, address, Role[role]), `ROLE_MISSING_${role}`);
    }
    const gatewayCheck = await check(catalog, { deployment: documentsDeployment, signer: registrarWallet.address, env: {} });
    assert(gatewayCheck.chainId === 43113 && gatewayCheck.authorizedRegistrar === true, 'DOCUMENT_REGISTRY_CHECK_FAILED');

    async function anchor(input) {
      const output = await writeOperation({ store, catalog, request: input, deployment: documentsDeployment, env });
      assert(output.state === 'confirmed', output.reason ?? 'ANCHOR_FAILED');
      return output;
    }

    async function openDeliverAck(caseId, handoffId, input) {
      await mined(cases.connect(signers.requester).open(caseId, organizations.requester, organizations.source, organizations.recipient));
      await mined(handoffs.connect(signers.source).deliver(
        handoffId, caseId, 1, organizations.source, organizations.recipient,
        referenceId(input.evidence), '0x' + input.evidence.sha256,
      ));
      await mined(handoffs.connect(signers.receiver).acknowledge(handoffId));
    }

    async function deadline() {
      const block = await provider.send('eth_getBlockByNumber', ['latest', false]);
      return BigInt(block.timestamp) + 3600n;
    }

    const casesRun = [];
    const observationDescriptor = {
      environment: 'anvil', chainId, rpcUrl: anvil.rpcUrl,
      contracts: Object.fromEntries(['CaseRegistry', 'HandoffRegistry', 'ApprovalRegistry'].map(name => [
        name, { address: addresses[name], abi: compiled[name].abi },
      ])),
    };

    const rejected = {
      ids: { organizationId: crypto.randomUUID(), expedienteId: crypto.randomUUID(), correlationId: crypto.randomUUID() },
      caseId: opaque('case:reject'), handoffId: opaque('handoff:reject'),
    };
    rejected.input = request('document_version', sha256(documentBytes), rejected.ids);
    await openDeliverAck(rejected.caseId, rejected.handoffId, rejected.input);
    await mined(approvals.connect(signers.reviewer).decide(rejected.handoffId, false, await deadline()));
    await reverts(manifests.connect(signers.reviewer), 'finalize', 'InvalidManifest',
      rejected.caseId, 1, rejected.handoffId, opaque('manifest:reject'));
    assert((await cases.getCase(rejected.caseId)).closedVersion === 0n, 'REJECTED_CASE_CLOSED');
    const rejection = await observeHandoff(observationDescriptor, { ...rejected, version: 1 });
    assert(rejection.status === 'rejected', 'REJECTED_DECISION_NOT_OBSERVED');
    casesRun.push({ name: 'rejection', caseId: rejected.caseId, handoffId: rejected.handoffId,
      closedVersion: 0, approved: false, observation: rejection });

    async function closeApproved(label) {
      const run = {
        ids: { organizationId: crypto.randomUUID(), expedienteId: crypto.randomUUID(), correlationId: crypto.randomUUID() },
        caseId: opaque(`case:${label}`), handoffId: opaque(`handoff:${label}`),
      };
      run.input = request('document_version', sha256(documentBytes), run.ids);
      await openDeliverAck(run.caseId, run.handoffId, run.input);
      await mined(approvals.connect(signers.reviewer).decide(run.handoffId, true, await deadline()));
      const manifest = request('manifest', sha256(documentBytes), run.ids);
      const manifestReference = referenceId(manifest.evidence);
      const preimage = await manifests.manifestBytes(run.handoffId, manifestReference);
      manifest.evidence.sha256 = sha256(preimage).slice(2);
      const args = [run.caseId, 1, run.handoffId, manifestReference];
      await reverts(manifests.connect(signers.reviewer), 'finalize', 'EvidenceNotRegistered', ...args);
      const documentEvidence = await anchor(run.input);
      const manifestEvidence = await anchor(manifest);
      const closeReceipt = await mined(manifests.connect(signers.reviewer).finalize(...args));
      const closed = await cases.connect(signers.verifier).getCase(run.caseId);
      const stored = await manifests.connect(signers.verifier).manifests(run.caseId);
      assert(closed.closedVersion === 1n, 'CASE_NOT_CLOSED');
      assert(stored.digest === sha256(preimage), 'MANIFEST_DIGEST_MISMATCH');
      assert((await verify(catalog, documentEvidence, sha256(documentBytes).slice(2), {})).status === 'match', 'DOCUMENT_MATCH_FAILED');
      assert((await verify(catalog, documentEvidence, sha256(alteredBytes).slice(2), {})).status === 'mismatch', 'DOCUMENT_MISMATCH_FAILED');
      assert((await verify(catalog, manifestEvidence, sha256(preimage).slice(2), {})).status === 'match', 'MANIFEST_MATCH_FAILED');
      const observation = await observeHandoff(observationDescriptor, { ...run, version: 1 });
      assert(observation.status === 'approved' && observation.closedVersion === '1', 'APPROVED_CLOSURE_NOT_OBSERVED');
      casesRun.push({
        name: label, caseId: run.caseId, handoffId: run.handoffId, closedVersion: 1, approved: true,
        documentTxHash: documentEvidence.txHash, manifestTxHash: manifestEvidence.txHash, closeTxHash: closeReceipt.hash,
        observation,
      });
    }

    await closeApproved('approval-close-1');
    await closeApproved('approval-close-2');

    const contracts = {
      ParticipantRegistry: {
        address: addresses.ParticipantRegistry, abi: compiled.ParticipantRegistry.abi,
        dependencies: DEPENDENCIES.ParticipantRegistry, constructorArgs: { admin: admin.address },
      },
      HandoffRegistry: {
        address: addresses.HandoffRegistry, abi: compiled.HandoffRegistry.abi,
        dependencies: DEPENDENCIES.HandoffRegistry, constructorArgs: { participants: addresses.ParticipantRegistry },
      },
      DocumentRegistry: {
        address: addresses.DocumentRegistry, abi: documentsArtifact.abi, contractVersion: documentsArtifact.contractVersion,
        dependencies: DEPENDENCIES.DocumentRegistry, constructorArgs: { registrar: registrarWallet.address },
        destination: documentsDeployment.destination,
      },
      CaseRegistry: {
        address: addresses.CaseRegistry, abi: compiled.CaseRegistry.abi,
        dependencies: DEPENDENCIES.CaseRegistry, constructorArgs: { participants: addresses.ParticipantRegistry },
        finalizer: addresses.ManifestRegistry,
      },
      ApprovalRegistry: {
        address: addresses.ApprovalRegistry, abi: compiled.ApprovalRegistry.abi,
        dependencies: DEPENDENCIES.ApprovalRegistry,
        constructorArgs: { cases: addresses.CaseRegistry, handoffs: addresses.HandoffRegistry },
      },
      ManifestRegistry: {
        address: addresses.ManifestRegistry, abi: compiled.ManifestRegistry.abi,
        dependencies: DEPENDENCIES.ManifestRegistry,
        constructorArgs: { documents: addresses.DocumentRegistry, approvals: addresses.ApprovalRegistry },
      },
    };

    const descriptor = {
      schemaVersion: '1.0.0', flowId: 'FJ-0001', environment: 'anvil', chainId: 43113,
      rpcUrl: anvil.rpcUrl, deploymentOrder: ORDER, steps, contracts,
      organizations, roles: Object.fromEntries(rolePlan.map(([role, organization, address]) => [role, { organization, address }])),
      admin: admin.address, registrar: registrarWallet.address,
      finalizer: { caseRegistry: addresses.CaseRegistry, manifestRegistry: addresses.ManifestRegistry, configuredOnce: true },
      validation: {
        order: true, dependencies: true, finalizer: true, fiveDistinctRoles: true, documentRegistryLocal: true,
      },
      rehearsal: casesRun,
    };
    const fujiPending = {
      schemaVersion: '1.0.0', flowId: 'FJ-0001', environment: 'fuji-c-chain', chainId: 43113,
      status: 'pending-authorization',
      rpcUrl: 'https://api.avax-test.network/ext/bc/C/rpc',
      rpcEnv: 'FOJASIA_FUJI_RPC_URL',
      documentRegistry: {
        address: '0x80F5ec1E80f227438d490A22c522aC94c1Ed086c',
        contractVersion: '1.0.0',
        registrar: '0x862b325d19d2747D4A5DFE1457BBa8F76F644541',
        note: 'Reutilizar el DocumentRegistry ya desplegado. Confirmar código, versión y registrar antes de conectar ManifestRegistry.',
      },
      admin: '',
      registrarKeystore: 'FOJASIA_KEYSTORE',
      registrarPasswordFile: 'FOJASIA_PASSWORD_FILE',
      organizations: { requester: '', source: '', recipient: '' },
      roles: { requester: '', source: '', receiver: '', reviewer: '', verifier: '' },
      contracts: {
        ParticipantRegistry: '', HandoffRegistry: '', CaseRegistry: '', ApprovalRegistry: '', ManifestRegistry: '',
      },
      requiredBeforeBroadcast: [
        'Autorización expresa para desplegar en Fuji C-Chain 43113 y gastar AVAX de prueba.',
        'RPC HTTPS de Fuji y chain ID 43113 comprobados antes de firmar.',
        'Cinco direcciones distintas para Requester, Source, Receiver, Reviewer y Verifier.',
        'Tres identificadores opacos de organización; ningún dato personal.',
        'Cuenta administrativa distinta de las cinco wallets de participación.',
        'Firmante técnico existente con AVAX de prueba; keystore y contraseña fuera de Git.',
        'Descriptor confirmado del DocumentRegistry de Fuji, con codeHash y rpcProfileId.',
        'Desplegar en el mismo orden que Anvil y fijar ManifestRegistry como finalizador una sola vez.',
      ],
    };

    writeJson(join(outDir, 'deployment-anvil.json'), descriptor);
    writeJson(join(outDir, 'fuji-pending.json'), fujiPending);
    console.log(JSON.stringify({
      status: 'ok', environment: 'anvil', chainId: 43113,
      descriptor: join(outDir, 'deployment-anvil.json'),
      fujiPending: join(outDir, 'fuji-pending.json'),
      addresses, roles: descriptor.roles, finalizer: descriptor.finalizer,
      validation: descriptor.validation, rehearsal: casesRun.map(({ name, closedVersion, approved }) => ({ name, closedVersion, approved })),
    }, null, 2));
  } finally {
    store.close();
    provider.destroy();
    anvil.child.kill('SIGTERM');
    rmSync(secrets, { recursive: true, force: true });
  }
}

main().catch(error => {
  console.error(JSON.stringify({ status: 'error', code: error.code ?? 'DEPLOY_FLOW_FAILED' }));
  process.exitCode = 1;
});
