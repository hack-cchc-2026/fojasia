"""Operator entry point for one approved private read and a sanitized result."""

from argparse import ArgumentParser
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .api import lookup_token


def main():
    parser = ArgumentParser(description="Read one authorized institutional record through the private service.")
    parser.add_argument("operation", choices=("sii/assessment", "tgr/contribution-debt"))
    operation = parser.parse_args().operation
    raw = sys.stdin.buffer.read(8193)
    if len(raw) > 8192:
        raise SystemExit("El archivo privado supera el tamaño permitido.")
    try:
        fields = json.loads(raw)
    except (UnicodeError, ValueError):
        raise SystemExit("El archivo privado debe ser JSON válido.") from None

    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + lookup_token().decode()}
    body = json.dumps({"mode": "live", "fields": fields}).encode()
    endpoint = f"http://127.0.0.1:8080/v1/lookups/{operation}"
    try:
        with urlopen(Request(endpoint, data=body, headers=headers), timeout=70) as response:
            result = json.load(response)
    except HTTPError as error:
        raise SystemExit(f"El servicio rechazó la consulta (HTTP {error.code}).") from None
    except (URLError, TimeoutError, ValueError):
        raise SystemExit("La consulta privada no devolvió un resultado comprobable.") from None

    summary = {field: result[field] for field in ("institution", "operation", "flow_version", "mode",
                                                  "status", "observed_at", "source_url")}
    summary["amount_present"] = result.get("amount_clp") is not None
    summary["period_present"] = result.get("period") is not None
    summary["certificate_available"] = result.get("certificate_available")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
