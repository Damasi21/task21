from django.db import migrations


def import_roles(apps,schema_editor):
    Participant=apps.get_model('projects','ProjectParticipant')
    Role=apps.get_model('configurations','ProjectRole')
    alias=schema_editor.connection.alias
    rows=Participant.objects.using(alias).exclude(role='').values_list('project__company_id','role').distinct()
    for company_id,name in rows.iterator():
        Role.objects.using(alias).get_or_create(company_id=company_id,name=name)


class Migration(migrations.Migration):
    dependencies=[('configurations','0005_projectrole'),('projects','0001_initial')]
    operations=[migrations.RunPython(import_roles,migrations.RunPython.noop)]
