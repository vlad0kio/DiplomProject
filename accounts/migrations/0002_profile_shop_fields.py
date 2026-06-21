from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='profile',
            name='shop_address',
            field=models.CharField(blank=True, max_length=255, verbose_name='Адрес магазина'),
        ),
        migrations.AddField(
            model_name='profile',
            name='shop_latitude',
            field=models.DecimalField(
                blank=True, decimal_places=6, max_digits=9, null=True, verbose_name='Широта',
            ),
        ),
        migrations.AddField(
            model_name='profile',
            name='shop_longitude',
            field=models.DecimalField(
                blank=True, decimal_places=6, max_digits=9, null=True, verbose_name='Долгота',
            ),
        ),
        migrations.AddField(
            model_name='profile',
            name='shop_name',
            field=models.CharField(blank=True, max_length=120, verbose_name='Название магазина'),
        ),
    ]
