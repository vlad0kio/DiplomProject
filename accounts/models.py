from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    location = models.CharField(max_length=100, blank=True)

    shop_name = models.CharField(max_length=120, blank=True, verbose_name='Название магазина')
    shop_address = models.CharField(max_length=255, blank=True, verbose_name='Адрес магазина')
    shop_latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True, verbose_name='Широта',
    )
    shop_longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True, verbose_name='Долгота',
    )

    birth_date = models.DateField(null=True, blank=True)
    website = models.URLField(max_length=200, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    # Настройки приватности
    show_email = models.BooleanField(default=False)
    show_phone = models.BooleanField(default=False)
    show_birth_date = models.BooleanField(default=False)

    # Статистика
    followers_count = models.PositiveIntegerField(default=0)
    following_count = models.PositiveIntegerField(default=0)

    # Временные метки
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Профиль {self.user.username}'

    @property
    def full_name(self):
        if self.user.first_name and self.user.last_name:
            return f'{self.user.first_name} {self.user.last_name}'
        return self.user.username

    @property
    def has_shop_location(self):
        return self.shop_latitude is not None and self.shop_longitude is not None

    @property
    def yandex_map_embed_url(self):
        if not self.has_shop_location:
            return ''
        lon = float(self.shop_longitude)
        lat = float(self.shop_latitude)
        return (
            f'https://yandex.ru/map-widget/v1/?ll={lon}%2C{lat}&z=16&l=map'
            f'&pt={lon},{lat},pm2rdm'
        )

    @property
    def yandex_map_link(self):
        if not self.has_shop_location:
            return ''
        lon = float(self.shop_longitude)
        lat = float(self.shop_latitude)
        return f'https://yandex.ru/maps/?pt={lon},{lat}&z=16&l=map'


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()