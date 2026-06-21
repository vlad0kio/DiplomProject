from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db.models import Q

from accounts.models import Profile
from .follow_utils import get_following_user_ids, is_following, notify_new_follower
from .models import Follow, FriendRequest, Friendship
from .user_search import search_users


def _wants_json(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _users_are_friends(user_a, user_b):
    return Friendship.objects.filter(
        (Q(user1=user_a) & Q(user2=user_b)) |
        (Q(user1=user_b) & Q(user2=user_a))
    ).exists()


def _clear_friendship_data(user_a, user_b):
    """Удалить дружбу и старые заявки между пользователями."""
    Friendship.objects.filter(
        (Q(user1=user_a) & Q(user2=user_b)) |
        (Q(user1=user_b) & Q(user2=user_a))
    ).delete()
    FriendRequest.objects.filter(
        Q(from_user=user_a, to_user=user_b) |
        Q(from_user=user_b, to_user=user_a)
    ).delete()


def _friend_action_response(request, success, message, redirect_name='friends'):
    if _wants_json(request):
        return JsonResponse({'success': success, 'message': message})
    if success:
        messages.success(request, message)
    else:
        messages.error(request, message)
    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect(redirect_name)


@login_required
def friends_list(request):
    friendships = Friendship.objects.filter(
        Q(user1=request.user) | Q(user2=request.user)
    )

    friends_list = []
    for friendship in friendships:
        if friendship.user1 == request.user:
            friend = friendship.user2
        else:
            friend = friendship.user1

        try:
            friend.profile = Profile.objects.get(user=friend)
        except Profile.DoesNotExist:
            friend.profile = Profile.objects.create(user=friend)

        friends_list.append(friend)

    incoming_requests = FriendRequest.objects.filter(
        to_user=request.user,
        status='pending'
    ).select_related('from_user')

    outgoing_requests = FriendRequest.objects.filter(
        from_user=request.user,
        status='pending',
    ).select_related('to_user', 'to_user__profile')

    context = {
        'title': 'Друзья',
        'friends': friends_list,
        'incoming_requests': incoming_requests,
        'outgoing_requests': outgoing_requests,
    }
    return render(request, 'friendships/friends.html', context)


@login_required
def search_friends(request):
    query = request.GET.get('q', '').strip()
    results = search_users(query, request.user)

    return render(request, 'friendships/search_friends.html', {
        'title': 'Поиск друзей',
        'query': query,
        'results': results,
    })


@login_required
@require_POST
def send_friend_request(request, user_id):
    try:
        to_user = get_object_or_404(User, id=user_id)

        if request.user.id == user_id:
            return _friend_action_response(
                request, False, 'Нельзя отправить запрос самому себе', 'search_friends'
            )

        if _users_are_friends(request.user, to_user):
            return _friend_action_response(
                request, False, 'Вы уже друзья с этим пользователем', 'search_friends'
            )

        existing_request = FriendRequest.objects.filter(
            from_user=request.user,
            to_user=to_user
        ).first()

        if existing_request:
            if existing_request.status == 'pending':
                return _friend_action_response(
                    request, False, 'Запрос уже отправлен и ожидает ответа', 'search_friends'
                )
            if existing_request.status == 'accepted':
                if _users_are_friends(request.user, to_user):
                    return _friend_action_response(
                        request, False, 'Вы уже друзья с этим пользователем', 'search_friends'
                    )
                existing_request.status = 'pending'
                existing_request.save()
                return _friend_action_response(
                    request, True, 'Запрос на дружбу отправлен', 'search_friends'
                )
            if existing_request.status == 'rejected':
                existing_request.status = 'pending'
                existing_request.save()
                return _friend_action_response(
                    request, True, 'Запрос отправлен повторно', 'search_friends'
                )

        reverse_request = FriendRequest.objects.filter(
            from_user=to_user,
            to_user=request.user,
            status='pending'
        ).first()

        if reverse_request:
            return _friend_action_response(
                request,
                False,
                'Этот пользователь уже отправил вам запрос на дружбу',
                'search_friends',
            )

        FriendRequest.objects.create(
            from_user=request.user,
            to_user=to_user,
            status='pending'
        )

        return _friend_action_response(
            request, True, 'Запрос на дружбу отправлен', 'search_friends'
        )

    except Exception:
        return _friend_action_response(
            request, False, 'Не удалось отправить запрос', 'search_friends'
        )


@login_required
@require_POST
def accept_friend_request(request, request_id):
    try:
        friend_request = get_object_or_404(
            FriendRequest,
            id=request_id,
            to_user=request.user,
            status='pending'
        )

        Friendship.objects.create(
            user1=friend_request.from_user,
            user2=friend_request.to_user
        )

        friend_request.status = 'accepted'
        friend_request.save()

        return _friend_action_response(
            request,
            True,
            f'Вы теперь друзья с {friend_request.from_user.username}',
            'friends',
        )

    except Exception:
        return _friend_action_response(request, False, 'Заявка не найдена', 'friends')


@login_required
@require_POST
def cancel_friend_request(request, user_id):
    """Отменить исходящую заявку в друзья (ожидает ответа)."""
    try:
        friend_request = FriendRequest.objects.filter(
            from_user=request.user,
            to_user_id=user_id,
            status='pending',
        ).first()
        if not friend_request:
            return _friend_action_response(
                request, False, 'Активная заявка не найдена', 'friends',
            )

        to_username = friend_request.to_user.username
        friend_request.delete()

        return _friend_action_response(
            request,
            True,
            f'Заявка для {to_username} отменена',
            'friends',
        )
    except Exception:
        return _friend_action_response(
            request, False, 'Не удалось отменить заявку', 'friends',
        )


@login_required
@require_POST
def reject_friend_request(request, request_id):
    try:
        friend_request = get_object_or_404(
            FriendRequest,
            id=request_id,
            to_user=request.user,
            status='pending'
        )

        friend_request.status = 'rejected'
        friend_request.save()

        return _friend_action_response(request, True, 'Заявка отклонена', 'friends')

    except Exception:
        return _friend_action_response(request, False, 'Заявка не найдена', 'friends')


@login_required
@require_POST
def remove_friend(request, user_id):
    try:
        friend = get_object_or_404(User, id=user_id)
        _clear_friendship_data(request.user, friend)

        return _friend_action_response(
            request,
            True,
            f'{friend.username} удалён из друзей',
            'friends',
        )

    except Exception:
        return _friend_action_response(request, False, 'Пользователь не найден', 'friends')


@login_required
@require_POST
def follow_user(request, user_id):
    try:
        target = get_object_or_404(User, pk=user_id)
        if request.user.id == target.id:
            return _friend_action_response(request, False, 'Нельзя подписаться на себя', 'search_friends')

        follow, created = Follow.objects.get_or_create(
            follower=request.user,
            following=target,
        )
        if not created:
            return _friend_action_response(
                request, False, 'Вы уже подписаны', 'search_friends',
            )

        notify_new_follower(request.user, target)
        return _friend_action_response(
            request, True, f'Вы подписались на {target.username}', 'search_friends',
        )
    except Exception:
        return _friend_action_response(request, False, 'Не удалось подписаться', 'search_friends')


@login_required
@require_POST
def unfollow_user(request, user_id):
    try:
        target = get_object_or_404(User, pk=user_id)
        deleted, _ = Follow.objects.filter(
            follower=request.user,
            following=target,
        ).delete()
        if not deleted:
            return _friend_action_response(
                request, False, 'Подписка не найдена', 'search_friends',
            )
        return _friend_action_response(
            request, True, f'Вы отписались от {target.username}', 'search_friends',
        )
    except Exception:
        return _friend_action_response(request, False, 'Не удалось отписаться', 'search_friends')


@login_required
def following_list(request):
    """Кого читает текущий пользователь."""
    follows = (
        Follow.objects.filter(follower=request.user)
        .select_related('following', 'following__profile')
        .order_by('-created_at')
    )
    users = [f.following for f in follows]
    return render(request, 'friendships/following.html', {
        'title': 'Подписки',
        'users': users,
    })