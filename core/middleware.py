# core/middleware.py
from datetime import timedelta

from django.utils import timezone
from django.apps import apps


class OnlineStatusMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            try:
                Profile = apps.get_model('accounts', 'Profile')
                now = timezone.now()
                stale_before = now - timedelta(minutes=5)

                # Сбрасываем "онлайн" у тех, кто давно не активен.
                Profile.objects.filter(
                    is_online=True,
                    last_seen__lt=stale_before,
                ).update(is_online=False)

                profile = request.user.profile
                profile.last_seen = now
                profile.is_online = True
                profile.save(update_fields=['last_seen', 'is_online'])
            except (Profile.DoesNotExist, AttributeError):
                pass

        response = self.get_response(request)
        return response