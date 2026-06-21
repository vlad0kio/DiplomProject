from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone
from datetime import timedelta


def site_name_processor(request):
    return {
        'site_name': getattr(
            settings,
            'SITE_DISPLAY_NAME',
            'Социальная сеть для любителей деревообработки',
        ),
    }


def notifications_processor(request):
    if not request.user.is_authenticated:
        return {}

    FriendRequest = apps.get_model('friendships', 'FriendRequest')
    Friendship = apps.get_model('friendships', 'Friendship')
    Notification = apps.get_model('core', 'Notification')

    from messaging.unread_utils import get_unread_messages_count

    unread_messages_count = get_unread_messages_count(request.user)

    friend_requests = FriendRequest.objects.filter(
        to_user=request.user,
        status='pending',
    ).select_related('from_user', 'from_user__profile').order_by('-created_at')

    friend_ids = set()
    for friendship in Friendship.objects.filter(Q(user1=request.user) | Q(user2=request.user)):
        friend_ids.add(
            friendship.user2_id if friendship.user1_id == request.user.id else friendship.user1_id
        )

    online_cutoff = timezone.now() - timedelta(minutes=5)
    online_friends = (
        User.objects.filter(
            id__in=friend_ids,
            profile__is_online=True,
            profile__last_seen__gte=online_cutoff,
        )
        .select_related('profile')[:12]
        if friend_ids
        else User.objects.none()
    )

    unread_notifications_count = Notification.objects.filter(
        user=request.user,
        is_read=False,
    ).count()

    pending_reports_count = 0
    if request.user.is_staff:
        Report = apps.get_model('moderation', 'Report')
        pending_reports_count = Report.objects.filter(status='pending').count()

    return {
        'unread_total': unread_messages_count,
        'unread_messages_count': unread_messages_count,
        'friend_requests': friend_requests,
        'friend_requests_count': friend_requests.count(),
        'online_friends': online_friends,
        'online_friends_count': online_friends.count(),
        'unread_notifications_count': unread_notifications_count,
        'pending_reports_count': pending_reports_count,
    }
