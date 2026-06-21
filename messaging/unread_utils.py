from .models import Message
from .support_utils import get_guest_unread_count


def get_unread_messages_count(user):
    """Все непрочитанные: личные + гостевые."""
    regular = Message.objects.filter(
        conversation__participants=user,
        is_read=False,
        is_deleted=False,
    ).exclude(sender=user).count()
    return regular + get_guest_unread_count(user)
