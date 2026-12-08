from django.http import JsonResponse

from .services.cnpj_ws import CnpjWsError, fetch_cnpj as fetch_cnpj_ws


def cnpj_ws_cnpj(request, cnpj):
    try:
        return JsonResponse({"ok": True, "data": fetch_cnpj_ws(cnpj)})
    except CnpjWsError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
