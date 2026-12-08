from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.companies.models import Company
from apps.configurations.models import CustomerGroup, Salesperson

from .forms import CustomerForm
from .models import Customer


class CustomerGroupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Empresa CRM")
        cls.other_company = Company.objects.create(name="Outra Empresa CRM")
        cls.group = CustomerGroup.objects.create(company=cls.company, name="Grupo Principal")
        cls.other_group = CustomerGroup.objects.create(company=cls.other_company, name="Outro Grupo")
        cls.user = get_user_model().objects.create_user(username="group_test", is_superuser=True)

    def form(self, group, instance=None):
        return CustomerForm(
            data={"name": "Cliente", "customer_type": "company", "status": "Lead", "group": group},
            company=self.company,
            instance=instance,
        )

    def test_group_links_multiple_customers_and_is_optional(self):
        for _ in range(2):
            form = self.form(self.group.pk)
            self.assertTrue(form.is_valid(), form.errors)
            customer = form.save(commit=False)
            customer.company = self.company
            customer.save()
            form.save_m2m()
        self.assertEqual(self.group.customers.count(), 2)
        self.assertTrue(self.form("").is_valid())

    def test_form_rejects_group_from_another_company(self):
        form = self.form(self.other_group.pk)
        self.assertFalse(form.is_valid())
        self.assertIn("group", form.errors)

    def test_inactive_group_is_preserved_for_existing_customer(self):
        customer = Customer.objects.create(company=self.company, name="Filial", group=self.group)
        self.group.is_active = False
        self.group.save()
        self.assertFalse(self.form(self.group.pk).is_valid())
        self.assertTrue(self.form(self.group.pk, instance=customer).is_valid())

    def test_configuration_creates_group_and_customer_page_displays_it(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        response = self.client.post(
            reverse("configurations:manage", args=["group"]),
            {"config_type": "group", "action": "create", "name": "HOLDING TESTE"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(CustomerGroup.objects.filter(company=self.company, name="Holding Teste").exists())
        response = self.client.get(reverse("customers:create"))
        self.assertContains(response, 'name="group"')
        self.assertContains(response, "Holding Teste")
        self.assertNotContains(response, "Outro Grupo")


class CustomerColumnFilterTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="CRM Filtros")
        other = Company.objects.create(name="Outro CRM")
        user = get_user_model().objects.create_user(username="filter_test", is_superuser=True)
        self.client.force_login(user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.seller = Salesperson.objects.create(company=self.company, name="Marcelo")
        self.customer = Customer.objects.create(company=self.company, name="Razao Comercial", suggested_name="Loja Suelen",
            trading_name="Fantasia Comercial", tax_id="12.345.678/0001-90", phone="(11) 3456-7890", whatsapp="(11) 98765-4321",
            segment="Construção", salesperson=self.seller, status="Ativo")
        self.second = Customer.objects.create(company=self.company, name="Outro Cliente", status="Lead")
        Customer.objects.create(company=other, name="Cliente Privado", segment="Segmento Privado", status="Status Privado", phone="(11) 3456-7890")

    def test_all_columns_can_be_combined_with_global_search(self):
        response = self.client.get(reverse("customers:list"), {
            "q": "Fantasia", "client": "Suelen", "tax_id": "12345678000190", "phone": "1134567890",
            "whatsapp": "11987654321", "segment": "Construção", "salesperson": str(self.seller.pk), "status": "Ativo",
        })
        self.assertEqual(list(response.context["customers"]), [self.customer])
        self.assertContains(response, 'value="Suelen"')
        self.assertContains(response, "customer-column-filters")
        self.assertNotContains(response, "Segmento Privado")
        self.assertNotContains(response, "Status Privado")

    def test_phone_filter_accepts_mask_and_partial_digits(self):
        for value in ("(11) 3456-7890", "34567890", "3456"):
            response = self.client.get(reverse("customers:list"), {"phone": value})
            self.assertEqual(list(response.context["customers"]), [self.customer])

    def test_empty_and_invalid_salesperson_filters(self):
        response = self.client.get(reverse("customers:list"), {"segment": "__empty__", "salesperson": "__empty__"})
        self.assertEqual(list(response.context["customers"]), [self.second])
        response = self.client.get(reverse("customers:list"), {"salesperson": "invalido"})
        self.assertEqual(list(response.context["customers"]), [])
