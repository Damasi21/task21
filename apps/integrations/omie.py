"""Paginated, tenant-scoped OMIE customer imports. Credentials never leave the server."""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.db import transaction
from django.db.models import Value
from django.db.models.functions import Replace
from django.utils import timezone

from apps.common.forms import normalize_registration_text
from apps.configurations.models import CustomerTag, CustomerStatus
from apps.contacts.models import Contact
from apps.customers.models import Customer
from .models import IntegrationConnection, OmieCustomerLink, OmieImportJob

ENDPOINT = "https://app.omie.com.br/api/v1/geral/clientes/"


class OmieError(Exception):
    pass


def fetch_clients(credentials, page):
    payload = {"call": "ListarClientes", "app_key": credentials["app_key"],
        "app_secret": credentials["app_secret"],
        "param": [{"pagina": page, "registros_por_pagina": 50, "apenas_importado_api": "N"}]}
    request = Request(ENDPOINT, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise OmieError("A OMIE recusou as credenciais. Confira App Key e App Secret.") from None
        if exc.code == 429:
            raise OmieError("Limite de consultas da OMIE atingido. Aguarde e tente novamente.") from None
        raise OmieError("A OMIE não conseguiu atender a consulta. Confira as chaves e tente novamente.") from None
    except (URLError, TimeoutError, ValueError):
        raise OmieError("Não foi possível consultar a OMIE. Confira a conexão e tente novamente.") from None
    if not isinstance(result, dict) or result.get("faultstring") or result.get("faultcode"):
        raise OmieError("A OMIE recusou a consulta. Confira as credenciais e tente novamente.")
    try:
        rows = result["clientes_cadastro"]
        pages = int(result["total_de_paginas"])
        returned_page = int(result["pagina"])
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows) or pages < 0 or returned_page != page:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise OmieError("A OMIE retornou uma lista de clientes inválida.") from None
    return rows, max(1, pages)


def text(row, key, maximum=180):
    return str(row.get(key) or "").strip()[:maximum]


def digits(value):
    return re.sub(r"\D", "", str(value or ""))


def city_name(value):
    return normalize_registration_text(" ".join(re.sub(r"\([^)]*\)", "", str(value or "")).split()))[:120]


def phone(row, index):
    number = digits(text(row, f"telefone{index}_ddd") + text(row, f"telefone{index}_numero"))
    if len(number) in (10, 11):
        return f"({number[:2]}) {number[2:-4]}-{number[-4:]}"
    return number[:30]


def import_client(connection, row):
    tags = row.get("tags") or []
    if not isinstance(tags, list) or not any(isinstance(tag, dict) and str(tag.get("tag", "")).strip().casefold() == "cliente" for tag in tags):
        return "skipped"
    remote_id = text(row, "codigo_cliente_omie", 40)
    name = normalize_registration_text(text(row, "razao_social") or text(row, "nome_fantasia"))
    if not remote_id or not name:
        raise OmieError("Um cliente da OMIE veio sem código ou nome. A página não foi importada.")
    company = connection.company
    link = OmieCustomerLink.objects.select_related("customer", "contact").filter(connection=connection, remote_id=remote_id).first()
    customer = link.customer if link else None
    document = text(row, "cnpj_cpf", 32)
    if customer is None and digits(document).strip("0"):
        normalized_document = Replace(Replace(Replace(Replace("tax_id", Value("."), Value("")), Value("/"), Value("")), Value("-"), Value("")), Value(" "), Value(""))
        matches = list(Customer.objects.filter(company=company).annotate(plain_tax_id=normalized_document).filter(plain_tax_id=digits(document))[:2])
        if len(matches) > 1:
            raise OmieError("Há clientes com o mesmo CNPJ/CPF no sistema. Corrija os duplicados e tente novamente.")
        customer = matches[0] if matches else None
        if customer and OmieCustomerLink.objects.filter(connection=connection, customer=customer).exclude(remote_id=remote_id).exists():
            raise OmieError("Dois códigos OMIE usam o mesmo CNPJ/CPF. Corrija esses cadastros antes de importar.")
    created = customer is None
    if created:
        default_status = CustomerStatus.objects.filter(company=company, is_active=True, is_default=True).first()
        customer = Customer(company=company, suggested_name=normalize_registration_text(text(row, "nome_fantasia")) or name,
            status="Inativo" if row.get("inativo") == "S" else (default_status.name if default_status else "Ativo"))
    values = {"name": name, "trading_name": normalize_registration_text(text(row, "nome_fantasia")),
        "tax_id": document, "customer_type": "person" if row.get("pessoa_fisica") == "S" else "company",
        "email": text(row, "email", 254).split(";")[0].strip().lower(), "phone": phone(row, 1),
        "website": text(row, "homepage", 200), "address_line": normalize_registration_text(text(row, "endereco", 255)),
        "street_number": text(row, "endereco_numero", 30), "complement": normalize_registration_text(text(row, "complemento", 120)),
        "neighborhood": normalize_registration_text(text(row, "bairro", 120)),
        "city": city_name(row.get("cidade")), "state": text(row, "estado", 80).upper(),
        "postal_code": text(row, "cep", 20)}
    address_changed = any((city_name(customer.city) if key == "city" else getattr(customer, key)) != values[key]
        for key in ("address_line", "street_number", "city", "state", "postal_code"))
    if address_changed:
        customer.latitude = customer.longitude = None
    for key, value in values.items():
        setattr(customer, key, value)
    customer.save()
    tag = CustomerTag.objects.filter(company=company, name__iexact="Cliente").first()
    if tag is None:
        tag = CustomerTag.objects.create(company=company, name="Cliente")
    customer.tags.add(tag)
    if link is None:
        link = OmieCustomerLink.objects.create(connection=connection, remote_id=remote_id, customer=customer)
    contact_name = normalize_registration_text(text(row, "contato", 160))
    if contact_name:
        contact = link.contact or customer.contacts.filter(company=company, name=contact_name).first()
        if contact is None:
            contact = Contact(company=company, customer=customer, is_primary=not customer.contacts.filter(is_primary=True, is_active=True).exists())
        contact.name = contact_name
        contact.email = customer.email
        contact.phone = customer.phone
        contact.save()
        link.contact = contact
        link.save(update_fields=["contact"])
    return "created" if created else "updated"


def advance_job(job):
    if job.state != "pending":
        return job
    next_page = job.page + 1
    try:
        rows, total_pages = (fetch_clients(job.connection.credentials, next_page) if job.entity == "customers" else fetch_catalog(job.connection.credentials, next_page, job.entity))
        with transaction.atomic():
            current = OmieImportJob.objects.select_for_update().get(pk=job.pk)
            if current.state != "pending" or current.page != job.page:
                return current
            for row in rows:
                outcome = (import_client(job.connection, row) if job.entity == "customers" else import_catalog(job.connection, row, job.entity))
                setattr(current, outcome, getattr(current, outcome) + 1)
            current.scanned += len(rows)
            current.page = next_page
            current.total_pages = total_pages
            if next_page >= total_pages:
                current.state = "complete"
                IntegrationConnection.objects.filter(pk=job.connection_id).update(last_sync_at=timezone.now(), last_error="", status=IntegrationConnection.Status.ACTIVE)
            current.save()
            return current
    except OmieError as exc:
        job.refresh_from_db()
        if job.state == "pending" and job.page == next_page - 1:
            job.state = "error"
            job.error = str(exc)
            job.save(update_fields=["state", "error", "updated_at"])
            IntegrationConnection.objects.filter(pk=job.connection_id).update(last_error=job.error, status=IntegrationConnection.Status.ERROR)
        return job


def job_payload(job):
    return {"id": job.pk, "entity": job.entity, "state": job.state, "page": job.page, "total_pages": job.total_pages,
        "percent": 100 if job.state == "complete" else min(99, round(100 * job.page / job.total_pages)) if job.total_pages else 0,
        "scanned": job.scanned, "created": job.created, "updated": job.updated, "skipped": job.skipped, "error": job.error}


def fetch_catalog(credentials, page, entity):
    product = entity == "products"
    endpoint = "https://app.omie.com.br/api/v1/" + ("geral/produtos/" if product else "servicos/servico/")
    params = {"pagina": page, "registros_por_pagina": 50, "apenas_importado_api": "N"} if product else {"nPagina": page, "nRegPorPagina": 50}
    payload = {"call": "ListarProdutos" if product else "ListarCadastroServico", "app_key": credentials["app_key"], "app_secret": credentials["app_secret"], "param": [params]}
    try:
        request = Request(endpoint, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if not isinstance(result, dict) or result.get("faultstring") or result.get("faultcode"):
            raise ValueError
        rows = result["produto_servico_cadastro" if product else "cadastros"]
        pages = int(result["total_de_paginas" if product else "nTotPaginas"])
        returned = int(result["pagina" if product else "nPagina"])
        if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows) or returned != page or pages < 0:
            raise ValueError
        return rows, max(1, pages)
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError):
        raise OmieError("Não foi possível consultar o catálogo Omie. Confira conexão, credenciais e limites da API.") from None


def import_catalog(connection, row, entity):
    from decimal import Decimal, InvalidOperation
    from django.core.exceptions import ValidationError
    from apps.products.models import Product
    from apps.services.models import Service
    from .models import OmieCatalogLink
    product = entity == "products"
    try:
        header = row if product else row["cabecalho"]
        remote = str(row["codigo_produto"] if product else row["intListar"]["nCodServ"])
        name = str(header["descricao" if product else "cDescricao"]).strip()
        price = Decimal(str(header.get("valor_unitario" if product else "nPrecoUnit", 0)))
        if not remote or remote == "0" or len(remote) > 40 or not name or not price.is_finite() or price < 0:
            raise ValueError
        link = OmieCatalogLink.objects.select_related("product", "service").filter(connection=connection, entity=entity, remote_id=remote).first()
        obj = (link.product if product else link.service) if link else None
        if obj and obj.company_id != connection.company_id:
            raise ValueError
        created = obj is None
        obj = obj or (Product if product else Service)(company=connection.company)
        obj.name = name[:180]
        obj.description = str(row.get("descr_detalhada", "") if product else row.get("descricao", {}).get("cDescrCompleta", ""))
        obj.is_active = (row.get("inativo") if product else row.get("info", {}).get("inativo")) != "S"
        if product:
            obj.sku = str(row.get("codigo", ""))[:80]
            obj.unit_price = price
        else:
            obj.base_price = price
        obj.full_clean()
        obj.save()
        if not link:
            OmieCatalogLink.objects.create(connection=connection, entity=entity, remote_id=remote, **{"product" if product else "service": obj})
        return "created" if created else "updated"
    except (KeyError, TypeError, ValueError, InvalidOperation, ValidationError):
        raise OmieError("Cadastro Omie inválido. A página não foi importada; revise os dados e tente novamente.") from None
