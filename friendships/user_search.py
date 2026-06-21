from django.contrib.auth.models import User
from django.db.models import Q

from accounts.models import Profile
from .follow_utils import is_following
from .models import FriendRequest, Friendship


def search_users(query, current_user):
    """Поиск пользователей по логину и имени с флагами дружбы/подписки."""
    query = (query or '').strip()
    if not query:
        return []

    results = User.objects.filter(
        Q(username__icontains=query)
        | Q(first_name__icontains=query)
        | Q(last_name__icontains=query),
    ).exclude(id=current_user.id)

    annotated = []
    for user in results:
        user.is_friend = Friendship.objects.filter(
            (Q(user1=current_user) & Q(user2=user))
            | (Q(user1=user) & Q(user2=current_user)),
        ).exists()
        user.is_following = is_following(current_user, user)
        user.sent_request = FriendRequest.objects.filter(
            from_user=current_user,
            to_user=user,
            status='pending',
        ).exists()
        user.received_request = FriendRequest.objects.filter(
            from_user=user,
            to_user=current_user,
            status='pending',
        ).first()

        try:
            user.profile = Profile.objects.get(user=user)
        except Profile.DoesNotExist:
            user.profile = Profile.objects.create(user=user)

        annotated.append(user)

    return annotated
