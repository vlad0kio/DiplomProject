from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('messaging', '0002_message_edit_delete'),
    ]

    operations = [
        migrations.AddField(
            model_name='message',
            name='attachment_type',
            field=models.CharField(
                blank=True,
                choices=[('', 'Без вложения'), ('post', 'Пост'), ('product', 'Товар')],
                default='',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='message',
            name='attachment_id',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='message',
            name='text',
            field=models.TextField(blank=True),
        ),
    ]
