import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { jsonFile } from '../src/common.mjs';
import { artifactHash, canonicalPlanHash } from '../src/fuji-institutional.mjs';

const root = 'deployments/fuji-c-chain/fojasia-institutional';
const deployment = jsonFile(`${root}/deployment.json`);
const gateway = jsonFile(`${root}/document-registry.json`);
const verification = jsonFile(`${root}/verification.json`);
const smoke = jsonFile(`${root}/smoke-register.json`);
const smokeVerification = jsonFile(`${root}/smoke-verification.json`);

test('published institutional descriptors keep confirmed Fuji addresses and inactive profile', () => {
  const config = jsonFile('config/fuji-institutional.json');
  assert.equal(deployment.sourceCommit, '97e8fd86718799828e286bd1378873d749e323a7');
  assert.equal(deployment.deploymentId, 'df7306cd-020d-4e30-8161-09f74ec16ddb');
  assert.equal(deployment.chainId, 43113);
  assert.equal(deployment.planHash, '76f1f46c34603c0a7c82e63ff9dc9a7d5ad4642d618dfd5420b519bf95109d33');
  assert.equal(deployment.planHash, canonicalPlanHash(config));
  assert.equal(deployment.artifactHash, '3105836bd4159aa351f3d710c6745b7ecd21fad0c9ac30207fffc8374c9f2414');
  assert.equal(deployment.artifactHash, artifactHash());
  assert.equal(deployment.activated, false);
  assert.equal(deployment.activeProfileUnchanged, 'fuji-c-chain');
  assert.equal(jsonFile('config/profiles.json').activeProfile, 'fuji-c-chain');
  assert.equal(deployment.contracts.ParticipantRegistry.address, '0x4EA3664EeE022d279b20F8EF100e192E6f881471');
  assert.equal(deployment.contracts.HandoffRegistry.address, '0x2d75dD7614c210b9F57086A36B682215d8fe8CF3');
  assert.equal(deployment.contracts.DocumentRegistry.address, '0x1235806bd3977D92Df0130518B16ED1478C19e80');
  assert.equal(deployment.contracts.CaseRegistry.address, '0x5209348F7840cbde9d4FEACF12E71159E6D72128');
  assert.equal(deployment.contracts.ApprovalRegistry.address, '0xCBCE6aAD88522700057eF45C8824DB262fc36E76');
  assert.equal(deployment.contracts.ManifestRegistry.address, '0xFd11F4ecc612800f119fBF82b8860217addfb18B');
  assert.equal(deployment.finalizer.manifestRegistry, deployment.contracts.ManifestRegistry.address);
  assert.equal(deployment.receipts.length, 15);
  assert.equal(deployment.receipts.every(step => step.state === 'confirmed' && step.receipt.txHash === step.txHash), true);
  assert.equal(deployment.historicalDocumentRegistry.address, '0x80F5ec1E80f227438d490A22c522aC94c1Ed086c');
  assert.equal(deployment.roles.reviewer, '0x918263ab70a889540DD8d0B7c841d5f7b56d42C5');
  assert.equal(gateway.destination.contractAddress, deployment.contracts.DocumentRegistry.address);
  assert.equal(gateway.destination.rpcProfileId, 'fuji-fojasia-institutional');
  assert.equal(gateway.destination.codeHash, deployment.contracts.DocumentRegistry.codeHash);
  assert.equal(gateway.activated, false);
  assert.equal(verification.contractsConfirmed, 6);
  assert.equal(verification.transactionsConfirmed, 15);
  assert.equal(verification.newFujiWrites, false);
  for (const name of Object.keys(deployment.contracts)) {
    const abi = jsonFile(`${root}/abi/${name}.json`);
    assert.equal(abi.contractName, name);
    assert.deepEqual(abi.abi, deployment.abi[name]);
  }
  assert.equal(smoke.txHash, '0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab');
  assert.equal(smoke.destination.contractAddress, '0x1235806bd3977D92Df0130518B16ED1478C19e80');
  assert.equal(smoke.evidence.reference, 'ev-66955dd66a355cb8e9023104f267e7ea');
  assert.equal(smoke.evidence.sha256, 'cb1eb478324659e5d071506abc64f97824f5a4f6db50600470e92d262e2c24bc');
  assert.equal(smoke.receipt.blockNumber, 62925735);
  assert.equal(smokeVerification.status, 'match');
  assert.equal(smokeVerification.checks.receiptSuccessful, true);
  assert.equal(smokeVerification.checks.eventMatches, true);
  assert.equal(smokeVerification.checks.readMatches, true);
  assert.equal(smokeVerification.registrationCount.institutional, 1);
  assert.equal(smokeVerification.registrationCount.historical, 4);
  const published = [
    readFileSync(`${root}/deployment.json`, 'utf8'),
    readFileSync(`${root}/document-registry.json`, 'utf8'),
    readFileSync(`${root}/verification.json`, 'utf8'),
    readFileSync(`${root}/smoke-register.json`, 'utf8'),
    readFileSync(`${root}/smoke-verification.json`, 'utf8'),
  ].join('\n');
  assert.equal(/rawTransaction|privateKey|mnemonic|password|keystore/i.test(published), false);
});
