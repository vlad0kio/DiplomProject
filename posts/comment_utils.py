from collections import defaultdict

from django.apps import apps

from .models import Comment

COMMENT_MAX_LENGTH = 500


def validate_comment_text(text):
    """Нормализация и проверка длины комментария."""
    text = (text or '').strip()
    if not text:
        return None, 'Комментарий не может быть пустым'
    if len(text) > COMMENT_MAX_LENGTH:
        return None, f'Комментарий не длиннее {COMMENT_MAX_LENGTH} символов'
    return text, None


def get_avatar_url(user):
    if hasattr(user, 'profile') and user.profile.avatar:
        return user.profile.avatar.url
    return ''


def serialize_comment(comment):
    parent_username = ''
    if comment.parent_id and comment.parent:
        parent_username = comment.parent.author.username
    return {
        'comment_id': comment.id,
        'post_id': comment.post_id,
        'username': comment.author.username,
        'avatar_url': get_avatar_url(comment.author),
        'text': comment.text,
        'parent_id': comment.parent_id,
        'parent_username': parent_username,
        'is_reply': bool(comment.parent_id),
    }


def attach_comment_threads(posts):
    """Корневые комментарии + flat_replies_list (все ответы в ветке, как в Instagram)."""
    post_ids = [p.id for p in posts]
    if not post_ids:
        return

    comments = (
        Comment.objects.filter(post_id__in=post_ids)
        .select_related('author', 'author__profile', 'parent', 'parent__author')
        .order_by('created_at')
    )
    by_post = defaultdict(list)
    for comment in comments:
        by_post[comment.post_id].append(comment)

    def collect_descendants(comment, replies_map, acc):
        for child in replies_map.get(comment.id, []):
            acc.append(child)
            collect_descendants(child, replies_map, acc)

    for post in posts:
        post_comments = by_post.get(post.id, [])
        if not post_comments:
            post.comment_threads = []
            continue

        comment_ids = {c.id for c in post_comments}
        replies_map = defaultdict(list)
        roots = []

        for comment in post_comments:
            if comment.parent_id is None:
                roots.append(comment)
            elif comment.parent_id not in comment_ids:
                roots.append(comment)
            else:
                replies_map[comment.parent_id].append(comment)

        for children in replies_map.values():
            children.sort(key=lambda c: c.created_at)

        for root in roots:
            flat = []
            collect_descendants(root, replies_map, flat)
            root.flat_replies_list = flat
            root.replies_list = []
            for item in flat:
                item.replies_list = []
                item.flat_replies_list = []

        post.comment_threads = sorted(roots, key=lambda c: c.created_at)


def attach_recent_comments(posts, limit=3):
    """Последние комментарии для превью в ленте (с указанием ответа)."""
    for post in posts:
        post.recent_comments = list(
            Comment.objects.filter(post=post)
            .select_related('author', 'author__profile', 'parent', 'parent__author')
            .order_by('-created_at')[:limit][::-1]
        )


def notify_for_comment(comment):
    Notification = apps.get_model('core', 'Notification')
    comment = (
        Comment.objects.select_related('author', 'parent__author', 'post__author')
        .get(pk=comment.pk)
    )
    post = comment.post
    author = comment.author
    recipients = []

    if comment.parent_id:
        parent = comment.parent
        if parent.author_id != author.id:
            recipients.append(parent.author)
        if post.author_id not in (author.id, parent.author_id):
            recipients.append(post.author)
        message_tpl = '{username} ответил(а) на ваш комментарий'
    else:
        if post.author_id != author.id:
            recipients.append(post.author)
        message_tpl = '{username} прокомментировал(а) ваш пост'

    message = message_tpl.format(username=author.username)
    seen = set()
    for user in recipients:
        if user.id in seen:
            continue
        seen.add(user.id)
        Notification.objects.create(
            user=user,
            notification_type='comment',
            message=message,
            related_object_id=post.id,
            related_object_type='post',
        )
