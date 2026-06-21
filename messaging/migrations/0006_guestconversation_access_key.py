import uuid

from django.db import migrations, models


def fill_access_keys(apps, schema_editor):
    GuestConversation = apps.get_model('messaging', 'GuestConversation')
    for conv in GuestConversation.objects.all():
        conv.access_key = uuid.uuid4()
        conv.save(update_fields=['access_key'])


class Migration(migrations.Migration):

    dependencies = [
        ('messaging', '0005_guest_token_persistence'),
    ]

    operations = [
        migrations.AddField(
            model_name='guestconversation',
            name='access_key',
            field=models.UUIDField(db_index=True, editable=False, null=True),
        ),
        migrations.RunPython(fill_access_keys, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='guestconversation',
            name='access_key',
            field=models.UUIDField(db_index=True, editable=False, unique=True),
        ),
    ]
