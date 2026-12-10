from decimal import Decimal
from datetime import timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from apps.companies.models import Company
from apps.configurations.models import CustomerGroup
from apps.customers.models import Customer
from apps.opportunities.models import Opportunity
from apps.proposals.models import Proposal
from apps.tasks.models import Task
from apps.contacts.models import Contact
from apps.interactions.models import Interaction

class GroupOverviewTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name="CRM")
        self.other=Company.objects.create(name="Outro CRM")
        self.user=get_user_model().objects.create_superuser(username="group360",password="test")
        self.client.force_login(self.user)
        session=self.client.session
        session["selected_company_id"]=self.company.pk
        session.save()
        self.group=CustomerGroup.objects.create(company=self.company,name="Grupo A")
        self.destination=CustomerGroup.objects.create(company=self.company,name="Grupo B")
        self.foreign=CustomerGroup.objects.create(company=self.other,name="Grupo privado")
        self.first=Customer.objects.create(company=self.company,name="Empresa Um",suggested_name="Loja Um",group=self.group)
        self.second=Customer.objects.create(company=self.company,name="Empresa Dois",suggested_name="Loja Dois",group=self.group)
        self.won=Opportunity.objects.create(company=self.company,customer=self.first,title="Venda Um",stage="won",amount=100)
        Opportunity.objects.create(company=self.company,customer=self.second,title="Venda Dois",stage="lost",amount=50)
        for index, customer in enumerate([self.first,self.second]):
            Proposal.objects.create(company=self.company,customer=customer,code=f"P{index}",title=f"Proposta {index}")
            Contact.objects.create(company=self.company,customer=customer,name=f"Contato {index}")
            Contact.objects.create(company=self.company,customer=customer,name=f"Contato extra {index}")
        Task.objects.create(company=self.company,customer=self.first,title="Concluída Um",status="done",outcome="effective")
        Task.objects.create(company=self.company,customer=self.second,title="Concluída Dois",status="done",outcome="busy")
        Task.objects.create(company=self.company,customer=self.first,title="Atrasada",due_at=timezone.now()-timedelta(days=1))
        self.note=Interaction.objects.create(company=self.company,customer=self.first,channel="note",subject="Histórico antigo",content="Registro do cliente",occurred_at=timezone.now()-timedelta(days=100))
        self.url=reverse("customers:group_detail",args=[self.group.pk])

    def test_selection_and_aggregate_have_no_join_duplication(self):
        selection=self.client.get(reverse("customers:overview_groups"))
        self.assertContains(selection,"Grupo A")
        self.assertContains(selection,"Grupo B")
        self.assertNotContains(selection,"Grupo privado")
        self.assertEqual(next(g.member_count for g in selection.context["groups"] if g.pk==self.group.pk),2)
        self.assertContains(self.client.get(reverse("customers:overview_list")),reverse("customers:overview_groups"))
        response=self.client.get(self.url)
        self.assertEqual(response.status_code,200)
        metrics=response.context["metrics"]
        self.assertEqual((metrics["customer_count"],metrics["proposal_count"],metrics["negotiation_count"]),(2,2,2))
        self.assertEqual((metrics["total_amount"],metrics["won_amount"],metrics["lost_amount"]),(Decimal(150),Decimal(100),Decimal(50)))
        self.assertEqual((metrics["total"],metrics["done"],metrics["effective"],metrics["ineffective"],metrics["overdue"]),(3,2,1,1,1))
        self.assertEqual(response.context["contacts"].count(),4)
        self.assertContains(response,"Loja Um")
        self.assertContains(response,"Loja Dois")
        self.assertContains(response,reverse("customers:detail",args=[self.first.pk]))

    def test_history_follows_current_customer_membership(self):
        self.first.group=self.destination
        self.first.save(update_fields=["group"])
        old=self.client.get(self.url)
        new=self.client.get(reverse("customers:group_detail",args=[self.destination.pk]))
        self.assertEqual(old.context["metrics"]["total_amount"],50)
        self.assertEqual(new.context["metrics"]["total_amount"],100)
        self.assertNotContains(old,"Histórico antigo")
        self.assertContains(new,"Histórico antigo")
        self.note.refresh_from_db()
        self.assertEqual(self.note.customer_id,self.first.pk)
        individual=self.client.get(reverse("customers:detail",args=[self.first.pk]))
        self.assertEqual(individual.context["metrics"]["total_amount"],100)
        self.assertContains(individual,"Histórico antigo")
        self.first.group=None
        self.first.save(update_fields=["group"])
        self.assertEqual(self.client.get(reverse("customers:group_detail",args=[self.destination.pk])).context["metrics"]["total_amount"],0)
        self.assertContains(self.client.get(reverse("customers:detail",args=[self.first.pk])),"Histórico antigo")

    def test_foreign_and_soft_deleted_records_are_excluded(self):
        inactive=Customer.objects.create(company=self.company,name="Removida",group=self.group,is_active=False)
        foreign=Customer.objects.create(company=self.other,name="Cliente privado",group=self.group)
        for customer, company in [(inactive,self.company),(foreign,self.other),(self.first,self.other)]:
            Opportunity.objects.create(company=company,customer=customer,title="Registro excluído",amount=999)
        Opportunity.objects.create(company=self.company,customer=self.first,title="Negociação inativa",amount=999,is_active=False)
        response=self.client.get(self.url)
        self.assertEqual(response.context["metrics"]["total_amount"],150)
        self.assertEqual(response.context["metrics"]["customer_count"],2)
        self.assertNotContains(response,"Registro excluído")
        self.assertNotContains(response,"Removida")
        self.assertNotContains(response,"Cliente privado")
        self.assertEqual(self.client.get(reverse("customers:group_detail",args=[self.foreign.pk])).status_code,404)
        self.destination.is_active=False
        self.destination.save()
        self.assertEqual(self.client.get(reverse("customers:group_detail",args=[self.destination.pk])).status_code,404)

    def test_empty_group_search_and_authentication(self):
        response=self.client.get(reverse("customers:group_detail",args=[self.destination.pk]))
        metrics=response.context["metrics"]
        self.assertEqual((metrics["total_amount"],metrics["customer_count"],metrics["effective_percent"]),(0,0,0))
        self.assertContains(response,"Nenhuma empresa vinculada atualmente")
        selection=self.client.get(reverse("customers:overview_groups"),{"q":"Grupo B"})
        self.assertContains(selection,"Grupo B")
        self.assertNotContains(selection,"Grupo A")
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code,302)
        self.assertEqual(self.client.get(reverse("customers:overview_groups")).status_code,302)
