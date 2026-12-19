(() => {
  'use strict';

  const DEMO_DATE = '2026-12-19';

  function deliveryChecklist({reference, received, corrected}) {
    return {
      asOf: DEMO_DATE,
      registration: reference,
      fiscal: {
        matches: received ? corrected === true : null,
        debt: received ? false : null,
        received: received === true,
        validUntil: '2026-12-31',
        source: 'Antecedente fiscal simulado',
        version: 'FISCAL-DEMO-v1',
      },
      cbr: {
        received: received === true,
        validUntil: '2026-12-31',
        source: 'CBR simulado',
        version: 'DOC-01-v1',
      },
      serviu: {
        started: true,
        received: false,
        validUntil: null,
        missing: ['Folio de formulario de prueba', 'Antecedente de elegibilidad simulado'],
        source: 'Formulario SERVIU simulado',
        version: 'SERVIU-DEMO-v1',
      },
    };
  }

  function fromDossier(document) {
    const input = deliveryChecklist({});
    // The integrated API identifies the attached synthetic inscription separately
    // from the outstanding title certificate and fiscal documents.
    input.registrationRecorded = document?.document_type === 'cn00_inscripcion';
    return input;
  }

  function evaluate({asOf, registration, registrationRecorded, fiscal, cbr, serviu}) {
    const hasRegistration = registrationRecorded === true || (
      Array.isArray(registration) && registration.length === 3 && registration.every(value => /^\d{1,8}$/.test(value))
    );
    const current = document => document.received === true &&
      typeof document.validUntil === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(document.validUntil) &&
      document.validUntil >= asOf;
    const missingServiu = serviu.missing.length ? serviu.missing :
      !serviu.started ? ['Inicio del formulario de prueba'] : [];
    const findings = [];
    if (fiscal.matches === false) findings.push('El rol fiscal y el del expediente no coinciden.');
    if (fiscal.debt === true) findings.push('Existe deuda de contribuciones en el antecedente simulado.');

    const items = [
      {
        id: 'cbr', label: 'Dominio vigente CBR', ...cbr,
        state: !hasRegistration ? 'blocked' : current(cbr) ? 'valid' : cbr.received ? 'expired' : 'pending',
        missing: hasRegistration ? [] : ['Fojas, número y año de inscripción'],
        owner: 'Gestor documental',
        nextStep: hasRegistration ? 'Confirmar la vigencia del antecedente recibido.' : 'Completar la inscripción ficticia.',
      },
      {
        id: 'fiscal', label: 'Avalúo y contribuciones', ...fiscal,
        state: findings.length ? 'review' : current(fiscal) && fiscal.matches === true && fiscal.debt === false
          ? 'valid' : fiscal.received && !current(fiscal) ? 'expired' : 'pending',
        missing: [], owner: findings.length ? 'Profesional revisor' : 'Gestor documental',
        nextStep: findings.length ? 'Registrar el hallazgo y resolverlo con revisión humana.' : 'Contrastar rol, deuda y vigencia.',
      },
      {
        id: 'serviu', label: 'Formulario SERVIU', ...serviu,
        state: missingServiu.length || !serviu.started || !serviu.received ? 'pending' : current(serviu) ? 'valid' : 'expired',
        missing: missingServiu, owner: 'Gestor documental',
        nextStep: missingServiu.length ? 'Completar los datos faltantes para revisión.' : 'Confirmar la recepción y vigencia en la demo.',
      },
    ];
    const pending = items.some(item => item.state !== 'valid');
    return {
      label: pending ? 'Entrega pendiente' : 'Borrador de entrega simulado',
      draftAllowed: !pending,
      canSend: false,
      items,
      findings,
    };
  }

  globalThis.FojasiaDelivery = Object.freeze({deliveryChecklist, fromDossier, evaluate});
})();
