# FIA-019 · Postas en Anvil y anclaje de origen en Fuji

El recorrido base de FJ-0001 conserva la recepción y su versión en el
expediente. En Hetzner, la revisión `95a7ab5affe23d5f2e16bceda3ccf773e7a7a68b`
permitió abrir Recepción desde Chromium y confirmar el recibo histórico del
documento versión 1 en DocumentRegistry de Fuji C-Chain (43113). El backend
comprobó la coincidencia de huella y mostró el contrato, la transacción y
el bloque de origen. La verificación del manifiesto se ensayó en su vista
propia. [Recibo del documento] · [Original y copia] · [CD de Hetzner].

## Ensayo de postas en Anvil

```sh
cd blockchain
npm ci
npm run test:flow
```

El bloque 1 da de alta roles de organizaciones sintéticas. Una cuenta con
rol receptor en otra organización recibe una denegación al intentar el acuse.
La entrega y el acuse legítimos emiten un evento cada uno. Al volver a minar
las mismas operaciones, sus recibos quedan sin eventos adicionales y la
posta conserva su estado. Revocar el rol de fuente impide otra entrega.
El ensayo completo cubre además revisión, cierre y verificación en Anvil.

Las pruebas usan cuentas de prueba efímeras de Anvil y su propia instancia
de DocumentRegistry. El despliegue adicional en Fuji y el ensayo con
las wallets del equipo tienen seguimiento en [despliegue institucional] y
[FIA-045].

[FIA-019]: https://github.com/hack-cchc-2026/fojasia/issues/22
[Recibo del documento]: https://github.com/hack-cchc-2026/fojasia/pull/86
[Original y copia]: https://github.com/hack-cchc-2026/fojasia/pull/64
[CD de Hetzner]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50451116319
[despliegue institucional]: https://github.com/hack-cchc-2026/fojasia/issues/78
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
