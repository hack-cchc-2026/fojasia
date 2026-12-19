# FIA-053 · Demo de Mis propiedades

En [la web de FojasIA](https://fojasia.layontronic.com/#mis-propiedades), abre
**Propiedades** y selecciona **Ver mis propiedades** para ingresar al área de
trabajo del piloto. Luego puedes
filtrar los predios autorizados por manzana y predio, con o sin guion.
Activa el seguimiento una vez y
vuelve a la sección después de las revisiones de servidor. El aviso y el
estado se cargan de PostgreSQL al entrar.

La prueba de interfaz acepta un rol para el entorno ficticio mediante
`FOJASIA_E2E_PARCEL_ROLE`. Reproduce el rechazo de un rol usado como
credencial, el ingreso con la credencial de prueba y el filtro local de los
predios autorizados. Desde la raíz del repositorio, en un entorno con
Playwright y Chromium, ejecuta:

```sh
FOJASIA_E2E_PARCEL_ROLE=223-554 python3 -B platform/tests/browser_navigation.py \
  NavigationTest.test_property_role_filters_only_the_authenticated_property_list
```

La [captura de Hetzner](evidence/fia-053-hetzner.png) muestra el aviso persistido
tras reabrir la página con el rol de prueba. El seguimiento se pausó después
del ensayo y el aviso quedó visible. La revisión desplegada fue
`5e149800b2a6fd960c7450544a9563aca24a54b8`. El [CD de esa revisión] verificó
el frontend y la API públicos. En la prueba del planificador, la primera
lectura estableció la referencia y la segunda, con la pestaña cerrada, agregó
un aviso. Una revisión posterior dejó ese único aviso.

Desde la raíz de `fojasia`, inicia la demo en la VM Lima `tahoe-mac-ci`:

```sh
sh property_tracking/run-lima.sh demo --interval 12
```

El comando usa el checkout vecino de `cchdc-platform`. El launcher reutiliza
la página base y el contrato de entrega de `platform/public`. En CN-00 usa el
recorrido autónomo de `web/property-demo/cn00/app.js`. Configura `PLATFORM_CHECKOUT`
si el checkout está en otra ubicación o `CN00_HTML` para abrir un prototipo
autónomo alternativo. El comando abre un túnel local a Lima en
[127.0.0.1:18082](http://127.0.0.1:18082/). `--port` permite elegir otro puerto.
Al detener el comando con Ctrl+C, la demo descarta su base efímera.

1. Abre la página inicial y presenta CN-00 con el expediente FJ-0001. Para las
   consultas institucionales, muestra la procedencia y el estado acreditado de
   cada portal según la [verificación de FIA-054]. En el
   checklist, muestra el formulario SERVIU simulado iniciado, los datos faltantes
   y la revisión humana. Mantén visible **Entrega pendiente**. Muestra la pausa
   y el rechazo por rol, y la comparación local de original, alterado y sin
   evidencia. Selecciona **Mis propiedades** al terminar ese recorrido.
2. Activa el seguimiento de Buin, rol 123-45. Cierra la pestaña. La primera
   revisión del servidor toma como referencia $70.000.000 CLP en julio de
   2026 y deja la bandeja vacía.
3. Espera unos 15 segundos con el navegador cerrado y vuelve a abrir
   [Mis propiedades](http://127.0.0.1:18082/mis-propiedades). La bandeja muestra
   el único aviso de **Simulación**, con el cambio a $75.000.000 CLP en
   diciembre de 2026 y el próximo paso sugerido. La interfaz carga el aviso
   persistido al entrar.
4. Vuelve a abrir la sección después de otro intervalo. La bandeja conserva
   un aviso cuando el servidor vuelve a observar el mismo valor.

La interfaz usa la cuenta sintética del entorno local y el mismo Bearer de
plataforma. Mis propiedades usa datos y avalúos ficticios. El servicio de
consulta puntual de FIA-054 se ejecuta por separado en la red privada.

```sh
sh property_tracking/run-lima.sh test
```

## FIA-056 · Ensayo del piloto

El 19/12/2026 se ensayó el candidato
`b4376b2a04663c4a553edce5fbba5b7788ebe521`. En Hetzner, el pie identificó
ese frontend y el estado de la API y el agente confirmó
`cf4395cf3044021702f36c6c2214410405a730ab`. Los archivos públicos
`app.js`, `delivery.js` y `styles.css` coincidieron con los del candidato.
La [validación previa en Hetzner] registró las etapas de CN-00 y el aviso
persistido al reabrir Mis propiedades.

En Lima, `sh property_tracking/run-lima.sh demo --interval 8` inició una
base efímera. Chromium abrió CN-00/FJ-0001 primero. En Checklist, SERVIU
mostró el folio faltante, responsable y próximo paso. El expediente quedó
en **Entrega pendiente** y el envío se mostró como objetivo futuro.

En Mis propiedades se activó el seguimiento de Buin 123-45 una vez.
La revisión inicial registró $70.000.000 CLP en julio de 2026 con cero
avisos. Tras cerrar la pestaña, el servidor registró $75.000.000 CLP en
diciembre de 2026. Al reabrir, un GET mostró un único aviso **Simulación**,
ambos períodos y el próximo paso. La revisión siguiente avanzó su fecha,
registró el mismo monto y conservó exactamente el mismo aviso.

Pasaron 13 pruebas de Chromium de la interfaz integrada, seis del contrato
de entrega y siete de seguimiento. Chromium cubrió las fuentes asistidas,
el bloqueo del CBR, la pausa por aprobación, el historial de rechazo y los
resultados Coincide, No coincide y No verificable con respuestas de prueba.
La [evidencia de Hetzner y Fuji] registra el recibo histórico y el ensayo
aislado de indisponibilidad RPC.

Alejandro aceptó el cierre del piloto con este resultado. Las lecturas
oficiales con predio autorizado siguen en [FIA-054]. Los dos ensayos con
Core Wallet siguen en [FIA-045], donde se referencia este ensayo de la
interfaz. El freeze se registra en [FIA-046].

[Issue FIA-053]: https://github.com/hack-cchc-2026/fojasia/issues/40
[CD de esa revisión]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
[validación previa en Hetzner]: https://github.com/hack-cchc-2026/fojasia/issues/48#issuecomment-7861284380
[evidencia de Hetzner y Fuji]: ../../platform/tests/fia-041-hetzner.md
[FIA-054]: https://github.com/hack-cchc-2026/fojasia/issues/93
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[FIA-046]: https://github.com/hack-cchc-2026/fojasia/issues/34

[verificación de FIA-054]: ../../institutional_lookup/README.md#comprobación-institucional-del-19-de-diciembre-de-2026
