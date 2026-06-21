from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('posts', '0003_postimage'),
    ]

    operations = [
        migrations.AddField(
            model_name='postimage',
            name='media_type',
            field=models.CharField(
                choices=[('image', 'Изображение'), ('video', 'Видео')],
                default='image',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='postimage',
            name='video',
            field=models.FileField(blank=True, null=True, upload_to='posts/videos/'),
        ),
        migrations.AlterField(
            model_name='postimage',
            name='image',
            field=models.ImageField(blank=True, null=True, upload_to='posts/'),
        ),
    ]
