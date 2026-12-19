# FIA-052 · Seguimiento predial simulado

El servidor revisa un predio ficticio de Buin, rol `9000-001`, aunque la
interfaz esté cerrada. La primera observación establece una referencia de
$70.000.000. La versión siguiente sube a $75.000.000 y queda en la bandeja
interna. Los valores, períodos y fuente son sintéticos.

## Reproducir desde la raíz

```sh
python3.12 -m venv .venv-followup
. .venv-followup/bin/activate
python -m pip install -r followup/requirements.txt
python -m unittest discover -s followup -v
demo_dir="$(mktemp -d)"
python -m followup.demo --database "$demo_dir/followup.sqlite3"
```

En una segunda terminal, pega el token que imprime el proceso y activa el seguimiento.

```sh
read -r demo_token
url=http://127.0.0.1:8000/v1/property-follow-ups
curl -fsS -X PUT -H "Authorization: Bearer $demo_token" \
  -H 'Content-Type: application/json' -d '{"active":true}' \
  "$url/buin-demo/9000/001"
```

Espera al menos 8 segundos sin consultar la API. Luego lee la bandeja.

```sh
curl -fsS -H "Authorization: Bearer $demo_token" "$url"
```

`alerts` contiene una entrada por el cambio de avalúo. Repite la lectura
después de otro intervalo. Su ID y el número de alertas se conservan.
Usa la misma base para comprobar la persistencia al reiniciar. Para repetir
el recorrido desde cero, vuelve a iniciar con un archivo nuevo.

## Alcance

El servidor de demo escucha en `127.0.0.1`. Usa un token aleatorio por arranque
y un predio sintético concedido a la cuenta de prueba. El router recibe la
identidad validada como dependencia. El backend comprueba el alcance por cuenta
y predio. La persistencia local usa SQLite para ejecutar la demo sin aprovisionar
servicios. El cursor, la lectura vigente y la alerta se guardan juntos bajo una
transacción de escritura. Un error conserva el cursor y la lectura anterior
para el siguiente intento. El contrato de consulta permite incorporar otra
fuente en FIA-054.

[FIA-052 en Grupo-CChdC](https://github.com/Grupo-CChdC/cchdc-agent/issues/27)
