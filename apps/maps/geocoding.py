import hashlib
import json
import re
import threading
import time
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import caches

ADDRESS_FIELDS = ("address_line", "street_number", "neighborhood", "city", "state", "postal_code")
_lock = threading.Lock()
_last_request = 0.0
STATES = dict(zip(
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(),
    ["Acre", "Alagoas", "Amapá", "Amazonas", "Bahia", "Ceará", "Distrito Federal", "Espírito Santo", "Goiás",
     "Maranhão", "Mato Grosso", "Mato Grosso do Sul", "Minas Gerais", "Pará", "Paraíba", "Paraná", "Pernambuco",
     "Piauí", "Rio de Janeiro", "Rio Grande do Norte", "Rio Grande do Sul", "Rondônia", "Roraima", "Santa Catarina",
     "São Paulo", "Sergipe", "Tocantins"],
))


class GeocodingError(Exception):
    pass


def address_values(source):
    return tuple(str(source.get(field, "") or "").strip() if isinstance(source, dict)
                 else str(getattr(source, field, "") or "").strip() for field in ADDRESS_FIELDS)


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", value.lower()).encode("ascii", "ignore").decode()))


def street_name(value):
    words = normalized(value).split()
    return " ".join(word for word in words if word not in {
        "rua", "avenida", "av", "travessa", "rodovia", "r", "doutor", "dr",
        "vereador", "vereadora", "de", "da", "do", "das", "dos",
    })


def locate_address(source):
    global _last_request
    cache = caches["geocoding"]
    street, number, neighborhood, city, state, postal_code = address_values(source)
    if not street or not city or not state:
        raise GeocodingError("Preencha endereço, cidade e estado para localizar no mapa.")
    full_state = STATES.get(state.upper(), state)
    query = ", ".join((f"{street} {number}".strip(), city, full_state, "Brasil"))
    # Neighborhoods and postal codes can disagree with OSM. Use CEP to rank results,
    # rather than making it a mandatory part of the provider's search expression.
    key = "geocode:v2:" + hashlib.sha256((settings.GEOCODING_URL + query.lower() + postal_code).encode()).hexdigest()
    with _lock:
        result = cache.get(key)
        if result is not None:
            return result
        time.sleep(max(0, 1.1 - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        request = Request(settings.GEOCODING_URL + "?" + urlencode({"q": query, "limit": 5}),
                          headers={"User-Agent": "Task21CRM/1.0", "Accept": "application/json"})
        try:
            with urlopen(request, timeout=8) as response:
                features = json.load(response).get("features", [])
            if not features:
                raise GeocodingError("Endereço não encontrado. Revise os dados ou informe as coordenadas manualmente.")
            candidates = []
            for feature in features:
                properties = feature.get("properties", {})
                found_city = properties.get("city") or properties.get("town") or properties.get("village")
                if properties.get("countrycode", "").upper() != "BR" or normalized(found_city or "") != normalized(city):
                    continue
                if normalized(properties.get("state", "")) != normalized(full_state):
                    continue
                found_street = properties.get("street") or properties.get("name", "")
                similarity = SequenceMatcher(None, street_name(street), street_name(found_street)).ratio()
                if not street_name(street) or similarity < 0.88:
                    continue
                exact_number = bool(number) and normalized(properties.get("housenumber", "")) == normalized(number)
                same_postcode = bool(postal_code) and re.sub(r"\D", "", properties.get("postcode", "")) == re.sub(r"\D", "", postal_code)
                # A street location is preferable to an unrelated business at another number.
                score = (exact_number, similarity, same_postcode, properties.get("type") == "street")
                candidates.append((score, feature))
            if not candidates:
                raise GeocodingError("Não encontrei uma rua compatível na cidade e estado informados. Revise o endereço.")
            _, feature = max(candidates, key=lambda candidate: candidate[0])
            lon, lat = feature["geometry"]["coordinates"][:2]
            latitude = Decimal(str(lat)).quantize(Decimal("0.000001"))
            longitude = Decimal(str(lon)).quantize(Decimal("0.000001"))
            if not latitude.is_finite() or not longitude.is_finite() or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError("invalid coordinates")
            properties = feature.get("properties", {})
            result = {"latitude": str(latitude), "longitude": str(longitude),
                      "approximate": not number or normalized(properties.get("housenumber", "")) != normalized(number),
                      "matched_address": ", ".join(filter(None, (properties.get("street") or properties.get("name"), properties.get("housenumber"), properties.get("city"), properties.get("state"))))}
            cache.set(key, result, 60 * 60 * 24 * 30)
            return result
        except (URLError, TimeoutError, OSError, ValueError, KeyError, TypeError, IndexError, InvalidOperation) as exc:
            raise GeocodingError("Não foi possível localizar o endereço agora. Tente novamente ou informe as coordenadas.") from exc
