# Identidad visual y accesibilidad de CN-00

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
