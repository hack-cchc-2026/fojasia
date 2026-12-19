# FIA-055 · Elegibilidad de entrega de CN-00

El contrato `platform/public/delivery.js` evalúa la inscripción CBR, la vigencia
de los antecedentes, la coincidencia del rol, la deuda de contribuciones y los
datos faltantes del formulario SERVIU simulado. La demo usa un corte fijo al 19
de diciembre de 2026. El resultado conserva el rol responsable, la procedencia
simulada, la versión y el próximo paso de cada antecedente.

Un bloqueo o una observación pendiente mantiene el expediente en **Entrega
pendiente**. Cuando todos los antecedentes están vigentes y resueltos, el
resultado permite preparar un borrador simulado. El envío futuro requiere
aprobación por rol. La integridad del manifiesto se evalúa por separado.

Desde la raíz de `fojasia`, ejecutar las pruebas del contrato con Node:

```sh
node --test platform/tests/delivery.test.cjs
```

Las pruebas modelan un formulario pendiente, una inscripción faltante, una
discrepancia con deuda, un documento vencido y la resolución sintética. La
interfaz que consume el contrato corresponde a [FIA-056]. [Issue FIA-055].

En la web integrada, el registro de una inscripción quita ese bloqueo del
CBR. La inscripción por sí sola deja pendientes el certificado de dominio,
el contraste fiscal y el formulario SERVIU. El mismo contrato muestra el
estado **Entrega pendiente** mientras falten los antecedentes.

[Issue FIA-055]: https://github.com/hack-cchc-2026/fojasia/issues/47
[FIA-056]: https://github.com/hack-cchc-2026/fojasia/issues/48
