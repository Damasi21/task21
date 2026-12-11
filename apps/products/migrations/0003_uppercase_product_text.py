from django.db import migrations


def uppercase_products(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    fields = ('name', 'sku', 'category', 'description', 'unit', 'ncm', 'sped_item', 'merchandise_origin', 'cest', 'ean_gtin')
    for product in Product.objects.using(schema_editor.connection.alias).all().iterator():
        values = {name: (getattr(product, name) or '').upper() for name in fields}
        Product.objects.using(schema_editor.connection.alias).filter(pk=product.pk).update(**values)


class Migration(migrations.Migration):
    dependencies = [('products', '0002_product_cest_product_ean_gtin_and_more')]
    operations = [migrations.RunPython(uppercase_products, migrations.RunPython.noop)]
