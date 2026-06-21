from django.db.models import Q

from .models import Follow, Friendship


def is_following(follower, target_user):
    if not follower.is_authenticated or follower.id == target_user.id:
        return False
    return Follow.objects.filter(follower=follower, following=target_user).exists()


def get_following_user_ids(user):
    return list(
        Follow.objects.filter(follower=user).values_list('following_id', flat=True),
    )


def get_following_feed_state(user, content='post'):
    """
    Состояние вкладки «Подписки» для ленты постов или товаров.
    no_subscriptions | no_posts_from_subscriptions | has_content
    """
    following_ids = get_following_user_ids(user)
    if not following_ids:
        return 'no_subscriptions'

    if content == 'product':
        from shop.models import Product
        has_content = Product.objects.filter(
            is_active=True,
            seller_id__in=following_ids,
        ).exists()
    else:
        from posts.models import Post
        has_content = Post.objects.filter(
            is_public=True,
            author_id__in=following_ids,
        ).exists()

    if not has_content:
        return 'no_posts_from_subscriptions'
    return 'has_content'


def users_are_friends(user_a, user_b):
    return Friendship.objects.filter(
        (Q(user1=user_a) & Q(user2=user_b)) | (Q(user1=user_b) & Q(user2=user_a)),
    ).exists()


def notify_new_follower(follower, following):
    from django.apps import apps

    Notification = apps.get_model('core', 'Notification')
    if follower.id == following.id:
        return
    Notification.objects.create(
        user=following,
        notification_type='follow',
        message=f'{follower.username} подписался(ась) на вас',
        related_object_id=follower.id,
        related_object_type='user',
    )
