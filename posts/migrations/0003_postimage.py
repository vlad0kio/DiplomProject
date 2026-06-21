from django.db import migrations, models
import django.db.models.deletion


def copy_legacy_images(apps, schema_editor):
    Post = apps.get_model('posts', 'Post')
    PostImage = apps.get_model('posts', 'PostImage')
    for post in Post.objects.exclude(image='').exclude(image__isnull=True):
        if post.image:
            PostImage.objects.get_or_create(
                post=post,
                order=0,
                defaults={'image': post.image},
            )


class Migration(migrations.Migration):

    dependencies = [
        ('posts', '0002_post_content_blank'),
    ]

    operations = [
        migrations.CreateModel(
            name='PostImage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('image', models.ImageField(upload_to='posts/')),
                ('order', models.PositiveSmallIntegerField(default=0)),
                ('post', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='images', to='posts.post')),
            ],
            options={
                'ordering': ['order', 'id'],
            },
        ),
        migrations.AddIndex(
            model_name='postimage',
            index=models.Index(fields=['post', 'order'], name='posts_posti_post_id_8c0f0d_idx'),
        ),
        migrations.RunPython(copy_legacy_images, migrations.RunPython.noop),
    ]
