from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from friendships.user_search import search_users
from .models import Notification


@login_required
def notifications(request):
    items = list(
        Notification.objects.filter(user=request.user).order_by('-created_at')[:80]
    )
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return render(request, 'core/notifications.html', {
        'title': 'Уведомления',
        'notifications': items,
    })


@login_required
def search_page(request):
    query = request.GET.get('q', '').strip()
    results = search_users(query, request.user)
    return render(request, 'core/search.html', {
        'title': 'Поиск',
        'query': query,
        'results': results,
    })


def custom_404_view(request, exception=None):
    return render(request, 'core/404.html', status=404)