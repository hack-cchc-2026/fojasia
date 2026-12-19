# FIA-053 · Demo de Mis propiedades

Desde la raíz de `fojasia`, inicia la demo en la VM Lima `tahoe-mac-ci`:

```sh
sh property_tracking/run-lima.sh demo --interval 12
```

El comando usa el checkout vecino de `cchdc-platform` y el prototipo local
`../FojasIA-Frontend-HACK-Prototipo.html`. Si están en otra ubicación, configura
`PLATFORM_CHECKOUT` o `CN00_HTML`. El comando abre un túnel local a Lima en
[127.0.0.1:18082](http://127.0.0.1:18082/). `--port` permite elegir otro puerto.
Al detener el comando con Ctrl+C, la demo descarta su base efímera.

1. Abre la página inicial y presenta CN-00 con el prototipo del expediente
   FJ-0001. Selecciona **Mis propiedades** al terminar ese recorrido.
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
plataforma. La demo emplea datos y avalúos ficticios. El servicio de consulta
mediante Playwright queda para FIA-054, después de la hackatón.

```sh
sh property_tracking/run-lima.sh test
```

[Issue FIA-053]: https://github.com/hack-cchc-2026/fojasia/issues/40
