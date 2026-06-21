import uuid

from django.db import migrations, models


def copy_session_to_token(apps, schema_editor):
    GuestConversation = apps.get_model('messaging', 'GuestConversation')
    SupportConversation = apps.get_model('messaging', 'SupportConversation')
    GuestClient = apps.get_model('messaging', 'GuestClient')

    seen_clients = set()
    for conv in GuestConversation.objects.all():
        if not conv.guest_token:
            conv.guest_token = conv.guest_session_key or str(uuid.uuid4())
            conv.save(update_fields=['guest_token'])
        if conv.guest_token not in seen_clients and conv.guest_name:
            GuestClient.objects.get_or_create(
                token=conv.guest_token,
                defaults={
                    'name': conv.guest_name,
                    'email': conv.guest_email or '',
                },
            )
            seen_clients.add(conv.guest_token)

    for conv in SupportConversation.objects.all():
        if not conv.guest_token:
            conv.guest_token = conv.guest_session_key or ''
            conv.save(update_fields=['guest_token'])


class Migration(migrations.Migration):

    dependencies = [
        ('messaging', '0004_guestconversation_guestmessage_supportconversation_and_more'),
    ]

    operations = [
        migrations.CreateModel(
            name='GuestClient',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('token', models.CharField(db_index=True, max_length=40, unique=True)),
                ('name', models.CharField(blank=True, max_length=120)),
                ('email', models.EmailField(blank=True, max_length=254)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Гостевой профиль',
                'verbose_name_plural': 'Гостевые профили',
            },
        ),
        migrations.AddField(
            model_name='guestconversation',
            name='guest_token',
            field=models.CharField(db_index=True, default='', max_length=40),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='guestconversation',
            name='guest_session_key',
            field=models.CharField(blank=True, db_index=True, max_length=40),
        ),
        migrations.AddField(
            model_name='supportconversation',
            name='guest_token',
            field=models.CharField(blank=True, db_index=True, max_length=40),
        ),
        migrations.RunPython(copy_session_to_token, migrations.RunPython.noop),
        migrations.AlterUniqueTogether(
            name='guestconversation',
            unique_together={('guest_token', 'recipient')},
        ),
    ]
