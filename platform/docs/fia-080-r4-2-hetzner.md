# FIA-080-R4.2 · Instalación administrativa en Hetzner

El [issue #153](https://github.com/hack-cchc-2026/fojasia/issues/153) coordina la instalación del montaje persistente para el journal de participantes. El [PR #134](https://github.com/hack-cchc-2026/fojasia/pull/134) incorpora ese montaje y su aprovisionamiento. El publicador exige una instalación administrativa para los cambios a Compose y al aprovisionamiento.

## Procedimiento

1. Confirma la ventana con el equipo, el acceso administrativo, el espacio libre, los enlaces actuales de publicación y la imagen de API. Registra por separado el baseline del CD y la revisión activa de API y agente.
2. Verifica el HEAD del PR, su CI y el commit fusionado. Espera el CI de `main` y prepara el release con `platform/runtime/package.sh <commit> <directorio-vacío>`.
3. Pausa el temporizador de publicación y comprueba que el servicio de despliegue haya terminado. Guarda el respaldo de PostgreSQL y de originales dentro de la VM, con permisos exclusivos de administración. Comprueba el catálogo del dump con `pg_restore --list` y registra el volumen en uso.
4. Ejecuta `platform/deploy/install-cn00.sh <commit>` desde el paquete instalado. Verifica el montaje `e2e-ops`, el propietario `10001:10001`, los permisos `0700` del directorio y `0600` de SQLite. Abre el journal con `open_checked_journal()`, compara la identidad devuelta con `current_identity()` y repite la comprobación tras reiniciar la API. Confirma que se preservaron el volumen de PostgreSQL, los originales y la conexión a la red privada de consultas.
5. Realinea el baseline con `platform/deploy/install-auto-publish.sh`. Publica el commit con `release_stack.py --revision <commit>` y `umask 022`, el mismo del servicio de CD. El publicador valida CI y aplica `check_contract`. Comprueba la versión en HTTPS y reactiva el temporizador de publicación. Verifica la ejecución de CD en GitHub Actions.
6. Comprueba en HTTPS la navegación, el acceso por enlace de un solo uso, la evidencia citada por el agente y el recibo de Fuji. Consulta el estado de la API y confirma `participantOps=false`, `fuji_writes_enabled()=False` y perfil activo `fuji-c-chain`.

Si falla una comprobación posterior al cambio, recupera la API con la imagen y el Compose de la revisión anterior, incluido el complemento de consulta privada. Restaura el enlace del frontend y el baseline del CD. Comprueba la salud en HTTPS antes de reactivar el temporizador. Conserva el volumen de PostgreSQL y los archivos originales durante la reversión.

El alcance de escritura y las aprobaciones de participantes se gestionan en [#80](https://github.com/hack-cchc-2026/fojasia/issues/80) y [#31](https://github.com/hack-cchc-2026/fojasia/issues/31). El [freeze de la demo](https://github.com/hack-cchc-2026/fojasia/issues/34) mantiene su validación propia.

## Evidencia del 19 de diciembre de 2026

- El candidato `ea15c32dfb391fa86f2d10c377362c1625fed2ef` pasó el [CI del PR](https://github.com/hack-cchc-2026/fojasia/actions/runs/50484341784), 13 pruebas y el recorrido CN-00 en Lima.
- El equipo autorizó la ventana de instalación. Se verificaron el acceso administrativo, 61 GB disponibles y los respaldos de PostgreSQL y originales. El primer preflight distinguió el baseline administrativo de la revisión activa. Un intento posterior revirtió API y frontend al detectar permisos insuficientes en los archivos públicos. Se recuperó HTTPS en `4f0516c0ec3da6c2f7a1157dc0be5c8ce4b601e2` y se corrigieron los permisos para el siguiente intento.
- Se instaló [`2f85b48a8aec5cc2d31f6a5617585260689cfaad`](https://github.com/hack-cchc-2026/fojasia/commit/2f85b48a8aec5cc2d31f6a5617585260689cfaad) tras el [CI de main](https://github.com/hack-cchc-2026/fojasia/actions/runs/50495942017). El frontend, la API y el agente sirvieron esa revisión en HTTPS y el [CD confirmó la publicación](https://github.com/hack-cchc-2026/fojasia/actions/runs/50496020669).
- La unidad de instalación terminó con éxito y el temporizador quedó activo. El journal fue reabierto tras reiniciar la API con la misma identidad e inodo. Se verificaron su montaje, dueño y permisos, el volumen original de PostgreSQL, los originales y la red privada de consultas.
- En Chromium se comprobó el avalúo oficial disponible sin sesión, la navegación entre Agente y Cero Reparo, la autenticación con enlace de un solo uso y su revocación, y una respuesta con cita. El recibo institucional y los seis contratos se verificaron en el bloque `62935383`. El manifiesto histórico devolvió «Coincide» y la ruta de participantes autenticada devolvió HTTP 404 con la función deshabilitada.
- Producción devolvió `participantOps=false`. El contenedor confirmó `fuji_writes_enabled()=False` y perfil activo `fuji-c-chain`. Las lecturas de verificación de esta instalación se hicieron sin firmar transacciones.
