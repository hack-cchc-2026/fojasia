# Flujo blockchain FJ-0001

El ensayo usa Anvil en loopback con chain ID 43113, wallets efímeras y documentos sintéticos. DocumentRegistry 1.0.0 y su gateway conservan su interfaz. Los cinco contratos adicionales están en `contracts/`. El alcance de esta rama es el núcleo EVM y su prueba integrada.

## Ejecución

Desde la raíz del repositorio:

```sh
nvm use
npm ci
npm run build
npm run build:flow
npm run deploy:flow
npm run test:flow
npm test
```

`build:flow` genera los ABI y bytecodes en `.fojasia/flow/`. `deploy:flow` inicia Anvil en loopback con chain ID 43113, despliega una instancia local de DocumentRegistry mediante el gateway y escribe el descriptor en `.fojasia/flow/deployment-anvil.json`. Ese archivo relaciona cada contrato con su dirección, ABI y dependencias. El mismo comando valida el orden, el finalizador y los cinco roles, y repite un rechazo y dos cierres aprobados. `test:flow` inicia su propio Anvil, prepara seis cuentas de Anvil (una de administración y cinco de participación) y fondea allí un firmante técnico efímero. El ensayo de cierre corre dos veces, con referencias independientes y los mismos cinco roles. Los recibos del gateway se verifican sobre esa instancia local.

Esta etapa permanece en Anvil. `.fojasia/flow/fuji-pending.json` enumera la configuración que habría que completar antes de un despliegue autorizado en Fuji: RPC HTTPS, DocumentRegistry existente, cinco direcciones distintas, organizaciones opacas, cuenta administrativa, firmante técnico y autorización expresa. No incluye claves ni autoriza el envío.

La preparación institucional posterior está en [fuji-institutional.md](fuji-institutional.md): perfil `fuji-fojasia-institutional`, Owner y Registrar separados, DocumentRegistry histórico preservado y gate PREPARE_ONLY. Los descriptores del despliegue confirmado están en [fia-078-despliegue-institucional.md](fia-078-despliegue-institucional.md). `deploy-flow.mjs` sigue siendo exclusivo de Anvil. El perfil activo permanece `fuji-c-chain`.

## Despliegue y recorrido de referencia

| Orden | Componente | Acción |
| --- | --- | --- |
| 1 | ParticipantRegistry | Desplegar con una cuenta administrativa de prueba. Dar de alta tres organizaciones opacas y conceder los roles Requester, Source, Receiver, Reviewer y Verifier a cinco direcciones distintas. |
| 2 | HandoffRegistry | Desplegar con ParticipantRegistry. La fuente podrá registrar la entrega y el receptor podrá acusar recibo, cada uno dentro de su organización. |
| 3 | DocumentRegistry | Conectar el despliegue de referencia a los anclajes, con su catálogo y descriptor confirmado. En Anvil el ensayo usa el gateway para desplegar una instancia local del mismo contrato. |
| 4 | CaseRegistry y ApprovalRegistry | Desplegar CaseRegistry con ParticipantRegistry y ApprovalRegistry con CaseRegistry y HandoffRegistry. La apertura fija las organizaciones solicitante, fuente y receptora. La decisión se vincula a la entrega inmutable, su acuse y su versión. |
| 5 | ManifestRegistry | Desplegar con DocumentRegistry y ApprovalRegistry. Configurar una sola vez la dirección de ManifestRegistry como finalizador de CaseRegistry. Comprobar las direcciones antes de fijar esa configuración. |

1. La wallet solicitante abre el caso con `CaseRegistry.open`. La fuente registra una entrega con `HandoffRegistry.deliver`. El receptor llama a `acknowledge` para esa posta.
2. La wallet revisora llama a `ApprovalRegistry.decide` con la decisión y su vigencia en segundos Unix. Un rechazo se conserva para esa posta. Si se necesita una nueva revisión, el expediente genera otra posta. La separación de funciones se comprueba también por dirección de wallet.
3. El worker autorizado ancla el hash SHA-256 del documento sintético mediante el gateway. El cierre exige que ese hash coincida con el de la entrega. El expediente mantiene en PostgreSQL su contexto, autorizaciones y auditoría.
4. Para cerrar, la plataforma obtiene los bytes exactos del manifiesto con `ManifestRegistry.manifestBytes(handoffId, manifestReferenceId)` y envía su SHA-256 al gateway como evidencia `manifest`, para la misma versión. La wallet revisora confirma el cierre con `finalize`. El contrato comprueba la aprobación vigente y ambos hashes en DocumentRegistry, y cierra el caso en la misma transacción.
5. La quinta wallet consulta el cierre. La aplicación verifica la huella del archivo candidato con la observación del gateway, sobre el contrato y la red de origen. Las lecturas de EVM son públicas y se sirven sin una transacción de la wallet verificadora. El permiso de consulta del expediente privado se aplica en la API.

## Referencias y verificación

Generar las referencias Gateway con el formato `ev-<32 hexadecimales>` y derivar los `bytes32` de DocumentRegistry con la función `referenceId` de `src/common.mjs`. Preparar el identificador de referencia del manifiesto antes de obtener sus bytes. El formato v1 es ABI binario, no texto JSON. Su dominio incluye cadena, contratos y referencias del caso, versión, posta, ruta y documento. No usar identificadores reales de personas u organizaciones como referencias públicas.

En un despliegue compartido, conservar la dirección, ABI y red de cada instancia. Registrar recibos definitivos y reconciliar envíos inciertos mediante el diario existente del gateway. El contrato de cierre comprueba el estado de los hashes en la misma cadena. La verificación independiente del recibo y su evento corresponde al gateway. El checklist de la aplicación y la lectura rápida de la línea de tiempo quedan en la plataforma.

Para cada ensayo registrar revisión Git, entorno, referencia sintética del caso, versión, resultado y comprobantes. Distinguir las transacciones de Anvil de las transacciones de Fuji y rotular las operaciones institucionales como simuladas.

## Configuración pendiente para Fuji

Completar estos campos fuera de Git y solo con autorización. El ensayo de esta rama no los usa.

| Campo | Valor pendiente |
| --- | --- |
| RPC | HTTPS de Fuji C-Chain; `FOJASIA_FUJI_RPC_URL` si no se usa el perfil público |
| DocumentRegistry | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`, versión 1.0.0; confirmar código y registrar `0x862b325d19d2747D4A5DFE1457BBa8F76F644541` |
| Firmante técnico | Keystore y archivo de contraseña ya custodiados; no crear otra wallet |
| Admin | Dirección de administración, distinta de las cinco wallets de rol |
| Roles | Cinco direcciones distintas: Requester, Source, Receiver, Reviewer, Verifier |
| Organizaciones | Tres `bytes32` opacos: solicitante, fuente y receptora |
| Contratos nuevos | Direcciones de ParticipantRegistry, HandoffRegistry, CaseRegistry, ApprovalRegistry y ManifestRegistry, vacías hasta el despliegue autorizado |
| Finalizador | ManifestRegistry, fijado una sola vez después de comprobar que tiene código |
