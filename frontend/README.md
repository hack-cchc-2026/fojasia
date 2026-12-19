# FIA-053 · Mis propiedades

Desde la raíz del repo, instala las dependencias de la demo una vez:

```sh
python3.12 -m venv .venv-followup
. .venv-followup/bin/activate
python -m pip install -r followup/requirements.txt
```

Inicia el servidor y abre el enlace de demo que imprime en la terminal.

```sh
demo_dir="$(mktemp -d)"
python -m frontend.demo --database "$demo_dir/followup.sqlite3"
```

1. Activa el seguimiento del rol ficticio `9000-001` de Buin.
2. Cierra la pestaña durante unos 8 segundos. El servidor establece la referencia
   y compara la observación siguiente en segundo plano.
3. Reabre el enlace de la terminal. Debes ver una alerta «Simulación» de
   $70.000.000 a $75.000.000, con los períodos y la acción sugerida.
4. Espera otro intervalo y recarga. La bandeja seguirá mostrando la misma alerta.

En la presentación, muestra esta escena después del recorrido CN-00. El enlace
contiene un token de demo local que se renueva por arranque. Para volver a la
primera observación, repite el comando con un directorio temporal nuevo.

```sh
python -m unittest discover -s followup -v
python -m unittest discover -s frontend -v
node --check frontend/predial.js
```

[FIA-053 en Grupo-CChdC](https://github.com/Grupo-CChdC/cchdc-platform/issues/36)
