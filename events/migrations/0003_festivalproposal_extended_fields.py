# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0002_festival_event_type_festival_hashtag_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='festivalproposal',
            name='cover_image',
            field=models.ImageField(blank=True, null=True, upload_to='festival_proposals/', verbose_name='Обложка'),
        ),
        migrations.AddField(
            model_name='festivalproposal',
            name='event_type',
            field=models.CharField(
                choices=[('offline', 'Очный (с местом)'), ('online', 'Онлайн')],
                default='offline',
                max_length=10,
                verbose_name='Формат',
            ),
        ),
        migrations.AddField(
            model_name='festivalproposal',
            name='hashtag',
            field=models.CharField(blank=True, max_length=80, verbose_name='Хештег'),
        ),
        migrations.AddField(
            model_name='festivalproposal',
            name='organizer_name',
            field=models.CharField(blank=True, max_length=200, verbose_name='Название организатора'),
        ),
        migrations.AddField(
            model_name='festivalproposal',
            name='organizer_type',
            field=models.CharField(
                choices=[('admin', 'Администрация'), ('community', 'Сообщество')],
                default='community',
                max_length=20,
                verbose_name='Тип организатора',
            ),
        ),
        migrations.AlterField(
            model_name='festivalproposal',
            name='location',
            field=models.CharField(blank=True, max_length=300, verbose_name='Место'),
        ),
        migrations.AlterField(
            model_name='festivalproposal',
            name='message',
            field=models.TextField(blank=True, verbose_name='Комментарий для администраторов'),
        ),
        migrations.AlterField(
            model_name='festivalproposal',
            name='proposed_end',
            field=models.DateField(blank=True, null=True, verbose_name='Дата окончания'),
        ),
        migrations.AlterField(
            model_name='festivalproposal',
            name='proposed_start',
            field=models.DateField(blank=True, null=True, verbose_name='Дата начала'),
        ),
    ]
