from django.db import migrations


def grant_admin_moderation(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    User.objects.filter(username='admin').update(is_staff=True, is_superuser=True)


def revoke_admin_moderation(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    User.objects.filter(username='admin').update(is_staff=False, is_superuser=False)


class Migration(migrations.Migration):

    dependencies = [
        ('moderation', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(grant_admin_moderation, revoke_admin_moderation),
    ]
