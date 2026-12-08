import io
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import Company
from apps.configurations.models import CustomerGroup, Salesperson
from apps.contacts.models import Contact
from apps.customers.forms import CustomerForm
from apps.customers.models import Customer
from .geocoding import GeocodingError, locate_address


class CustomerMapTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="CRM")
        self.other = Company.objects.create(name="Outro CRM")
        self.user = get_user_model().objects.create_user(username="map_test", is_superuser=True)
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        group = CustomerGroup.objects.create(company=self.company, name="Holding")
        seller = Salesperson.objects.create(company=self.company, name="Vendedor")
        self.customer = Customer.objects.create(company=self.company, name="Razao", suggested_name="Nome Sugerido",
            latitude="-23.550520", longitude="-46.633308", group=group, salesperson=seller, segment="Comercio", status="Ativo")
        Contact.objects.create(company=self.company, customer=self.customer, name="Principal", is_primary=True,
                               phone="(11) 3456-7890", whatsapp="(11) 98765-4321")
        Contact.objects.create(company=self.company, customer=self.customer, name="Secundario")

    def test_map_includes_all_and_popup_data_but_no_other_company(self):
        Customer.objects.create(company=self.other, name="Privado", latitude=1, longitude=1)
        Customer.objects.create(company=self.company, name="Excluido", is_active=False, latitude=1, longitude=1)
        for index in range(105):
            Customer.objects.create(company=self.company, name=f"Cliente {index}", latitude=0, longitude=0)
        Customer.objects.create(company=self.company, name="Pendente")
        response = self.client.get(reverse("maps:home"))
        self.assertEqual(len(response.context["points"]), 106)
        self.assertEqual(len(response.context["pending"]), 1)
        point = next(p for p in response.context["points"] if p["id"] == self.customer.pk)
        self.assertEqual(point["name"], "Nome Sugerido")
        self.assertEqual(point["group"], "Holding")
        self.assertEqual(point["contact"], "Principal")
        self.assertEqual(point["phone"], "(11) 3456-7890")
        self.assertEqual(point["whatsapp"], "(11) 98765-4321")
        self.assertEqual(point["salesperson"], "Vendedor")
        self.assertEqual(point["segment"], "Comercio")
        self.assertEqual(point["status"], "Ativo")
        self.assertNotContains(response, "Privado")
        self.assertNotContains(response, "Excluido")
        for field in ("salesperson_id", "segment", "status"):
            self.assertContains(response, f'data-map-filter="{field}"')

    def test_authentication_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("maps:home")).status_code, 302)
        self.assertEqual(self.client.post(reverse("maps:locate")).status_code, 302)

    @patch("apps.maps.views.locate_address", return_value={"latitude": "-23.000000", "longitude": "-46.000000", "approximate": False})
    def test_location_endpoint(self, locate):
        self.assertEqual(self.client.get(reverse("maps:locate")).status_code, 405)
        response = self.client.post(reverse("maps:locate"), {"address_line": "Rua Teste", "city": "São Paulo", "state": "SP"})
        self.assertTrue(response.json()["ok"])

    @patch("apps.customers.views.locate_address", return_value={"latitude": "-22.000000", "longitude": "-45.000000"})
    def test_save_resolves_changed_address(self, locate):
        data = {"name": "Cliente", "customer_type": "company", "status": "Ativo", "address_line": "Rua Nova",
                "city": "São Paulo", "state": "SP", "latitude": str(self.customer.latitude), "longitude": str(self.customer.longitude),
                "contacts-TOTAL_FORMS": "0", "contacts-INITIAL_FORMS": "0"}
        response = self.client.post(reverse("customers:update", args=[self.customer.pk]), data)
        self.assertEqual(response.status_code, 302)
        self.customer.refresh_from_db()
        self.assertEqual(float(self.customer.latitude), -22)
        locate.assert_called_once()

    @patch("apps.customers.views.locate_address", side_effect=GeocodingError("Indisponivel"))
    def test_failed_lookup_saves_customer_without_stale_pin(self, locate):
        data = {"name": "Cliente", "customer_type": "company", "status": "Ativo", "address_line": "Rua Nova",
                "city": "São Paulo", "state": "SP", "contacts-TOTAL_FORMS": "0", "contacts-INITIAL_FORMS": "0"}
        response = self.client.post(reverse("customers:update", args=[self.customer.pk]), data)
        self.assertEqual(response.status_code, 302)
        self.customer.refresh_from_db()
        self.assertIsNone(self.customer.latitude)
        self.assertIsNone(self.customer.longitude)

    def test_coordinates_validation(self):
        base = {"name": "Teste", "customer_type": "company", "status": "Lead"}
        for coordinates in ({"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": 181}, {"latitude": 0}):
            form = CustomerForm(data={**base, **coordinates}, company=self.company)
            self.assertFalse(form.is_valid())


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
                         "geocoding": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "map-tests"}})
class GeocodingTests(TestCase):
    def setUp(self):
        caches["geocoding"].clear()
        self.address = {"address_line": "Avenida Paulista", "street_number": "1000", "city": "São Paulo", "state": "SP"}

    @patch("apps.maps.geocoding.urlopen")
    def test_coordinates_order_precision_and_cache(self, fetch):
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-46.12345678, -23.12345678]}, "properties": {"countrycode": "BR", "housenumber": "1000", "street": "Avenida Paulista", "city": "São Paulo", "state": "São Paulo"}}
        ]}))
        result = locate_address(self.address)
        self.assertEqual(result["latitude"], "-23.123457")
        self.assertEqual(result["longitude"], "-46.123457")
        self.assertFalse(result["approximate"])
        self.assertEqual(locate_address(self.address), result)
        self.assertEqual(fetch.call_count, 1)

    @patch("apps.maps.geocoding.urlopen")
    def test_missing_address_does_not_call_provider(self, fetch):
        with self.assertRaises(GeocodingError):
            locate_address({"city": "São Paulo"})
        fetch.assert_not_called()

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_no_results_are_not_saved_as_coordinates(self, fetch, sleep):
        fetch.return_value.__enter__.return_value = io.StringIO('{"features": []}')
        with self.assertRaises(GeocodingError):
            locate_address(self.address)

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_result_from_wrong_city_is_rejected(self, fetch, sleep):
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-46, -23]}, "properties": {"city": "Santos", "street": "Avenida Paulista", "countrycode": "BR"}}
        ]}))
        with self.assertRaises(GeocodingError):
            locate_address(self.address)

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_spelling_variation_and_neighborhood_do_not_block_street(self, fetch, sleep):
        address = {"address_line": "Avenida Comendador Camillo Julio", "street_number": "2056",
                   "neighborhood": "Jardim Ibiti Do Paco", "city": "Sorocaba", "state": "SP", "postal_code": "18086000"}
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-47.4419555, -23.4536446]}, "properties": {
                "name": "Avenida Comendador Camilo Júlio", "type": "street", "city": "Sorocaba", "state": "São Paulo", "countrycode": "BR"}}
        ]}))
        result = locate_address(address)
        self.assertEqual(result["latitude"], "-23.453645")
        self.assertTrue(result["approximate"])
        self.assertIn("Camilo", result["matched_address"])
        self.assertNotIn("Ibiti", fetch.call_args.args[0].full_url)

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_checks_all_results_for_correct_city_and_number(self, fetch, sleep):
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-45, -20]}, "properties": {"street": "Avenida Paulista", "city": "Santos", "state": "São Paulo", "countrycode": "BR"}},
            {"geometry": {"coordinates": [-46, -23]}, "properties": {"street": "Avenida Paulista", "housenumber": "1000", "city": "São Paulo", "state": "São Paulo", "countrycode": "BR"}}
        ]}))
        result = locate_address(self.address)
        self.assertEqual(result["latitude"], "-23.000000")
        self.assertFalse(result["approximate"])

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_vereador_title_does_not_reject_matching_street(self, fetch, sleep):
        address = {"address_line": "Rua Sergio Leopoldino Alves", "street_number": "156",
                   "city": "Santa Bárbara D'Oeste", "state": "SP", "postal_code": "13456166"}
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-47.3830849, -22.7612462]}, "properties": {
                "name": "Rua Vereador Sérgio Leopoldino Alves", "type": "street", "city": "Santa Bárbara d'Oeste",
                "state": "São Paulo", "countrycode": "BR", "postcode": "13457-190"}}
        ]}))
        result = locate_address(address)
        self.assertEqual(result["latitude"], "-22.761246")
        self.assertEqual(result["longitude"], "-47.383085")
        self.assertTrue(result["approximate"])

    @patch("apps.maps.geocoding.time.sleep")
    @patch("apps.maps.geocoding.urlopen")
    def test_vereador_title_does_not_accept_another_persons_street(self, fetch, sleep):
        address = {"address_line": "Rua Sergio Leopoldino Alves", "street_number": "156",
                   "city": "Santa Bárbara D'Oeste", "state": "SP"}
        fetch.return_value.__enter__.return_value = io.StringIO(json.dumps({"features": [
            {"geometry": {"coordinates": [-47, -22]}, "properties": {
                "name": "Rua Vereador João Silva", "city": "Santa Bárbara d'Oeste", "state": "São Paulo", "countrycode": "BR"}}
        ]}))
        with self.assertRaises(GeocodingError):
            locate_address(address)
