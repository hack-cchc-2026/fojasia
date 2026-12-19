# Identidad visual y accesibilidad de CN-00

## Portada y expediente inspirados en Data Bien Raíz

La revisión del [issue #81] incorporó la portada de
`Data Bien Raiz - disenos/03-landing-hero` en el acceso público de CN-00.
Los accesos de portada llevan al checklist, a la evidencia del agente y a
la verificación del manifiesto. El panel de progreso del expediente usa
los estados que entrega la API para inscripción, aprobación, recepción y
manifiesto. En móvil, el contenido de la etapa aparece antes del panel.

`portada-predial.jpg` se sirve desde el propio sitio. El despliegue
verifica su formato y sus bytes junto a los demás archivos públicos.
La configuración activa de Caddy autoriza la ruta y la carga de imágenes
del mismo origen. Para la primera publicación, instalar esa configuración
con `activate-cn00-edge.sh` y actualizar el publicador con
`install-auto-publish.sh`. El instalador guarda una copia de solo lectura
de los dos archivos activos para que el servicio aislado valide el release.
La huella de la API se calcula separadamente de los archivos del frontend.

Capturas del recorrido con datos de prueba.
[Portada](identity-evidence/data-bien-raiz-portada.jpg) ·
[Expediente y progreso](identity-evidence/data-bien-raiz-expediente.jpg) ·
[Portada móvil](identity-evidence/data-bien-raiz-movil.jpg).

[issue #81]: https://github.com/hack-cchc-2026/fojasia/issues/81

## Base visual anterior

La interfaz usa superficies claras, azul `#0B4582` para las acciones
principales y azul claro `#D3DEF2` para la etapa activa. Los estados tienen
texto y colores semánticos propios. Se usa la tipografía del sistema y un
tema claro que también se aplica cuando el navegador prefiere el modo oscuro.

En las combinaciones revisadas, el contraste fue 9,60:1 para el botón
principal, 9,93:1 para el texto de la etapa activa y 5,75:1 o superior para
el texto de los avisos semánticos. Los bordes de los campos alcanzaron
3,60:1 sobre blanco. Chromium comprobó el foco visible de teclado a 320 px,
el recorrido de CN-00, el rechazo, los estados de verificación y el aviso al
reabrir Mis propiedades con respuestas sintéticas.

```sh
node --test platform/tests/delivery.test.cjs
python3 platform/deploy/auto_publish.py --check platform/public
python3 -B platform/tests/browser_navigation.py -v
```

Las capturas pertenecen al fixture local. [Checklist a 1280 px](identity-evidence/cn00-checklist-desktop.png)
y [rechazo a 320 px](identity-evidence/cn00-rechazo-mobile.png).
La revisión conjunta del equipo se registra en el [issue #81](https://github.com/hack-cchc-2026/fojasia/issues/81).

## FIA-038 · Revisión del panel y las aprobaciones

El 19/12/2026 Alejandro confirmó que Lorenzo y Lautaro ya habían revisado
el panel, el checklist y las aprobaciones de FIA-038. La [especificación UX/UI]
y el [prototipo HTML] documentan el diseño revisado. El [issue FIA-038] deja
constancia de la confirmación de cierre.

| Recorrido | Evidencia en FJ-0001 |
| --- | --- |
| Navegación y checklist | CN-00 abre el caso P0, CN-01 usa el mismo expediente y CN-02 a CN-04 se muestran en Roadmap. Las ocho etapas están visibles y el checklist mantiene la entrega pendiente cuando falta evidencia. [Navegación] · [Checklist] |
| Panel del agente y aprobación | El ensayo usó la API y el agente del piloto con datos ficticios. La bandeja muestra rol, origen, destino, alcance y versión documental. El historial muestra la decisión y el modo simulado. [Integración] · [Aprobaciones] |
| Rechazo sin avance | El ensayo de Hetzner confirmó que la recepción sigue bloqueada tras el rechazo. Chromium verificó el historial y la versión de la solicitud a 320 px. [Prueba de rechazo](fia-041-hetzner.md) |

[especificación UX/UI]: https://docs.google.com/document/d/14eUbSWpqk9zyXkm9zZ0ujqo6nxemQlppj3Q12FeDg_U/edit
[prototipo HTML]: https://drive.google.com/file/d/13Qcn4V3vOzh_-L8lqBtRD-4uHLN75k9I/view
[issue FIA-038]: https://github.com/hack-cchc-2026/fojasia/issues/7
[Navegación]: https://github.com/hack-cchc-2026/fojasia/issues/13#issuecomment-7861281869
[Checklist]: https://github.com/hack-cchc-2026/fojasia/issues/47#issuecomment-7861372047
[Integración]: https://github.com/hack-cchc-2026/fojasia/issues/18#issuecomment-7861366804
[Aprobaciones]: https://github.com/hack-cchc-2026/fojasia/issues/32#issuecomment-7861927777
