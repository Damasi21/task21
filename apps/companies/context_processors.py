from .utils import get_selected_company


def selected_company(request):
    if not hasattr(request, "user") or not request.user.is_authenticated:
        return {"selected_company": None}

    return {"selected_company": get_selected_company(request)}
