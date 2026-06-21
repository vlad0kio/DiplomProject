from django.contrib.auth.models import User


def get_moderators():
    return User.objects.filter(is_staff=True).select_related('profile').order_by('username')


def can_manage_moderators(user):
    return user.is_authenticated and user.is_superuser


def add_moderator(actor, username):
    if not can_manage_moderators(actor):
        return False, 'Недостаточно прав для управления модераторами'

    username = (username or '').strip()
    if not username:
        return False, 'Укажите имя пользователя'

    user = User.objects.filter(username__iexact=username).first()
    if not user:
        return False, f'Пользователь @{username} не найден'

    if not user.is_active:
        return False, 'Нельзя назначить модератором заблокированный аккаунт'

    if user.is_staff:
        return False, f'@{user.username} уже модератор'

    user.is_staff = True
    user.save(update_fields=['is_staff'])
    return True, f'@{user.username} назначен модератором'


def remove_moderator(actor, user_id):
    if not can_manage_moderators(actor):
        return False, 'Недостаточно прав для управления модераторами'

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return False, 'Некорректный пользователь'

    user = User.objects.filter(pk=user_id, is_staff=True).first()
    if not user:
        return False, 'Модератор не найден'

    if user.id == actor.id:
        return False, 'Нельзя снять права модерации с самого себя'

    if user.is_superuser:
        return False, 'Нельзя снять права с главного администратора'

    user.is_staff = False
    user.save(update_fields=['is_staff'])
    return True, f'@{user.username} больше не модератор'
