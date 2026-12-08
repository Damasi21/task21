import json
import re
from json import JSONDecodeError
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


class CnpjWsError(Exception):
    pass


def only_digits(value):
    return re.sub(r"\D", "", value or "")


def fetch_cnpj(cnpj):
    cnpj_digits = only_digits(cnpj)

    if len(cnpj_digits) != 14:
        raise CnpjWsError("Informe um CNPJ com 14 digitos.")

    request = Request(
        f"https://publica.cnpj.ws/cnpj/{cnpj_digits}",
        headers={"Accept": "application/json", "User-Agent": "Task21 CRM Comercial"},
    )
    opener = build_opener(ProxyHandler({}))

    try:
        with opener.open(request, timeout=15) as response:
            payload = response.read().decode("utf-8")
        return json.loads(payload)
    except HTTPError as exc:
        if exc.code == 404:
            raise CnpjWsError("CNPJ nao encontrado no CNPJ.ws.") from exc
        if exc.code == 429:
            raise CnpjWsError("Limite de consultas do CNPJ.ws atingido. Tente novamente em instantes.") from exc
        if exc.code in {502, 503, 504}:
            raise CnpjWsError("O CNPJ.ws esta temporariamente indisponivel. Tente novamente em instantes.") from exc
        raise CnpjWsError("O CNPJ.ws nao respondeu corretamente.") from exc
    except (URLError, TimeoutError) as exc:
        raise CnpjWsError("Nao foi possivel conectar ao CNPJ.ws.") from exc
    except JSONDecodeError as exc:
        raise CnpjWsError("O CNPJ.ws retornou uma resposta invalida.") from exc
