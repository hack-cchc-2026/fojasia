const assert = require('node:assert/strict');
const {test} = require('node:test');
require('../public/delivery.js');

const {deliveryChecklist, fromDossier, evaluate} = globalThis.FojasiaDelivery;
const demoCase = {reference: ['12848', '821', '2021'], received: true, detected: true, corrected: true};

test('a recorded inscription unlocks the CBR prerequisite without establishing fiscal or SERVIU receipt', () => {
  const before = evaluate(fromDossier(null));
  assert.equal(before.items[0].state, 'blocked');
  const after = evaluate(fromDossier({document_type: 'cn00_inscripcion'}));
  assert.deepEqual(after.items.map(item => item.state), ['pending', 'pending', 'pending']);
  assert.equal(after.label, 'Entrega pendiente');
  assert.equal(after.canSend, false);
});

test('the CN-00 fixture retains the pending SERVIU form with accountable next steps', () => {
  const outcome = evaluate(deliveryChecklist(demoCase));
  const serviu = outcome.items.find(item => item.id === 'serviu');
  assert.equal(outcome.label, 'Entrega pendiente');
  assert.equal(serviu.started, true);
  assert.equal(serviu.received, false);
  assert.equal(serviu.state, 'pending');
  assert.equal(serviu.owner, 'Gestor documental');
  assert.equal(serviu.source, 'Formulario SERVIU simulado');
  assert.equal(serviu.version, 'SERVIU-DEMO-v1');
  assert.equal(serviu.missing.length, 2);
  assert.match(serviu.nextStep, /Completar/);
  assert.equal(outcome.draftAllowed, false);
  assert.equal(outcome.canSend, false);
});

test('missing registration blocks CBR even after a simulated receipt', () => {
  const outcome = evaluate(deliveryChecklist({...demoCase, reference: null}));
  assert.equal(outcome.items[0].state, 'blocked');
  assert.equal(outcome.draftAllowed, false);
});

test('fiscal discrepancy and debt produce independent human review findings', () => {
  const input = deliveryChecklist({...demoCase, corrected: false});
  input.fiscal.debt = true;
  const outcome = evaluate(input);
  assert.equal(outcome.items[1].state, 'review');
  assert.equal(outcome.items[1].owner, 'Profesional revisor');
  assert.equal(outcome.findings.length, 2);
  assert.equal(outcome.canSend, false);
});

test('a document due on the demo date passes but an expired document blocks the draft', () => {
  const input = deliveryChecklist(demoCase);
  input.serviu = {...input.serviu, missing: [], received: true, validUntil: input.asOf};
  assert.equal(evaluate(input).draftAllowed, true);
  input.cbr.validUntil = '2026-12-18';
  assert.equal(evaluate(input).items[0].state, 'expired');
  assert.equal(evaluate(input).draftAllowed, false);
});

test('all evidence resolved yields a simulated draft independently of integrity and never authorizes a send', () => {
  const input = deliveryChecklist(demoCase);
  input.serviu = {...input.serviu, missing: [], received: true, validUntil: '2026-12-31'};
  const outcome = evaluate({...input, integrity: 'not_verifiable'});
  assert.deepEqual(outcome, evaluate({...input, integrity: 'match'}));
  assert.equal(outcome.label, 'Borrador de entrega simulado');
  assert.equal(outcome.draftAllowed, true);
  assert.equal(outcome.canSend, false);
});
