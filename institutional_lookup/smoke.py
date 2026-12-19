"""Check an isolated fixture deployment without logging its token or supplied fields."""

import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .api import lookup_token


def request(operation, fields, status=200, *, mode="fixture", authenticated=True):
    headers = {"Content-Type": "application/json"}
    if authenticated:
        headers["Authorization"] = "Bearer " + lookup_token().decode()
    body = json.dumps({"mode": mode, "fields": fields}).encode()
    endpoint = f"http://127.0.0.1:8080/v1/lookups/{operation}"
    try:
        with urlopen(Request(endpoint, data=body, headers=headers), timeout=45) as response:
            assert response.status == status
            return json.load(response)
    except HTTPError as error:
        assert error.code == status, (operation, error.code, status)
        return json.load(error)


def main():
    parcel = {"commune": "El Bosque", "block": 9001, "lot": 42}
    sii = "sii/assessment"
    request(sii, parcel, 401, authenticated=False)
    if os.environ.get("FOJASIA_LOOKUP_LIVE"):
        # Validate the gate without making an institutional request.
        assert request(sii, parcel | {"lot": -1}, 422, mode="live")["detail"] == "invalid_fields"
        assert request("cbr-buin/property-index", {}, 403, mode="live")["detail"] == "live_operation_disabled"
    else:
        assert request(sii, parcel, 403, mode="live")["detail"] == "live_operation_disabled"
    request("sii/unknown", parcel, 404)
    result = request(sii, parcel)
    assert (result["mode"], result["status"], result["amount_clp"]) == ("fixture", "ok", 12_345_678)
    missing = request(sii, parcel | {"lot": 43})
    assert missing["status"] == "not_found" and missing["flow_version"] == result["flow_version"]
    cbr = "cbr-buin/property-index"
    index = {"foja": 9001, "number": 42, "year": 2021}
    assert request(cbr, index)["status"] == "ok"
    assert request(cbr, index | {"year": 2022})["status"] == "manual_required"
    assert request(cbr, index | {"year": 2023})["status"] == "not_found"
    result = request("tgr/contribution-debt", parcel | {"region": 13})
    assert result["mode"] == "fixture" and result["status"] == "ok" and result["certificate_available"]
    print("FIA-054: tres portales ficticios, coincidencias, intervención manual, autenticación y alcance real verificados.")


if __name__ == "__main__":
    main()
