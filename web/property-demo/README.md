# FIA-053 · Demo de Mis propiedades

En [la web de FojasIA](https://fojasia.layontronic.com/#mis-propiedades), abre
Mis propiedades con la credencial del rol. Activa el seguimiento una vez y
vuelve a la sección después de las revisiones de servidor. El aviso y el
estado se cargan de PostgreSQL al entrar.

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

El comando usa el checkout vecino de `cchdc-platform` y el mismo frontend CN-00
que se publica en Hetzner, desde `platform/public`. Configura `PLATFORM_CHECKOUT`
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

[Issue FIA-053]: https://github.com/hack-cchc-2026/fojasia/issues/40
[CD de esa revisión]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143

[verificación de FIA-054]: ../../institutional_lookup/README.md#comprobación-institucional-del-19-de-diciembre-de-2026
