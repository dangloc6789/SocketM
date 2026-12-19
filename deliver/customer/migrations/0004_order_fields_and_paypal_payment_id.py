from django.db import migrations, models


def null_zip_to_empty(apps, schema_editor):
    OrderModel = apps.get_model('customer', 'OrderModel')
    OrderModel.objects.filter(zip_code__isnull=True).update(zip_code='')


class Migration(migrations.Migration):

    dependencies = [
        ('customer', '0003_ordermodel_is_paid'),
    ]

    operations = [
        migrations.AlterField(
            model_name='ordermodel',
            name='email',
            field=models.EmailField(blank=True, max_length=254),
        ),
        # IntegerField -> CharField in two steps so existing NULL zip codes survive.
        migrations.AlterField(
            model_name='ordermodel',
            name='zip_code',
            field=models.CharField(blank=True, max_length=10, null=True),
        ),
        migrations.RunPython(null_zip_to_empty, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='ordermodel',
            name='zip_code',
            field=models.CharField(blank=True, max_length=10),
        ),
        migrations.AddField(
            model_name='ordermodel',
            name='paypal_payment_id',
            field=models.CharField(blank=True, max_length=64, null=True, unique=True),
        ),
    ]
