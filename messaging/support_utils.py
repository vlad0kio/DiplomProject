from django.contrib.auth.models import User
from django.db.models import Count, Q

from .guest_utils import get_guest_identity, get_guest_token
from .models import (
    GuestConversation,
    GuestMessage,
    SupportConversation,
    SupportMessage,
)


def get_or_create_guest_conversation(request, recipient):
    token = get_guest_token(request)
    identity = get_guest_identity(request)
    session_key = getattr(request.session, 'session_key', None) or ''
    conversation, _ = GuestConversation.objects.get_or_create(
        guest_token=token,
        recipient=recipient,
        defaults={
            'guest_session_key': session_key,
            'guest_name': identity['name'],
            'guest_email': identity.get('email', ''),
        },
    )
    updates = {}
    if conversation.guest_name != identity['name']:
        updates['guest_name'] = identity['name']
    if conversation.guest_email != identity.get('email', ''):
        updates['guest_email'] = identity.get('email', '')
    if session_key and conversation.guest_session_key != session_key:
        updates['guest_session_key'] = session_key
    if updates:
        for key, value in updates.items():
            setattr(conversation, key, value)
        conversation.save(update_fields=[*updates.keys(), 'updated_at'])
    return conversation


def get_guest_messages_for_conversation(conversation, viewer_user=None, guest_token=None, guest_session_key=None):
    token = guest_token or guest_session_key
    messages = list(conversation.messages.select_related('sender_user').order_by('created_at'))
    if viewer_user and viewer_user.id == conversation.recipient_id:
        GuestMessage.objects.filter(
            conversation=conversation,
            sender_is_guest=True,
            is_read=False,
        ).update(is_read=True)
    elif token and conversation.guest_token == token:
        GuestMessage.objects.filter(
            conversation=conversation,
            sender_is_guest=False,
            is_read=False,
        ).update(is_read=True)
    return messages


def get_guest_conversations_for_recipient(user):
    conversations = GuestConversation.objects.filter(
        recipient=user,
    ).annotate(
        unread_count=Count(
            'messages',
            filter=Q(messages__is_read=False, messages__sender_is_guest=True),
        ),
    ).order_by('-updated_at')
    for conv in conversations:
        conv.last_message = conv.get_last_message()
        conv.is_guest_chat = True
    return conversations


def get_guest_unread_count(user):
    return GuestMessage.objects.filter(
        conversation__recipient=user,
        sender_is_guest=True,
        is_read=False,
    ).count()


def get_guest_client_conversations(guest_token):
    conversations = GuestConversation.objects.filter(
        guest_token=guest_token,
    ).select_related('recipient', 'recipient__profile').annotate(
        unread_count=Count(
            'messages',
            filter=Q(messages__is_read=False, messages__sender_is_guest=False),
        ),
    ).order_by('-updated_at')
    for conv in conversations:
        conv.other_user = conv.recipient
        conv.last_message = conv.get_last_message()
    return conversations


def get_guest_client_unread_count(guest_token):
    return GuestMessage.objects.filter(
        conversation__guest_token=guest_token,
        sender_is_guest=False,
        is_read=False,
    ).count()


def get_or_create_support_conversation(request):
    if request.user.is_authenticated:
        conversation = SupportConversation.objects.filter(
            user=request.user,
            status=SupportConversation.STATUS_OPEN,
        ).first()
        if conversation:
            return conversation
        return SupportConversation.objects.create(user=request.user)

    token = get_guest_token(request)
    identity = get_guest_identity(request)
    session_key = getattr(request.session, 'session_key', None) or ''
    conversation = SupportConversation.objects.filter(
        guest_token=token,
        status=SupportConversation.STATUS_OPEN,
    ).first()
    if conversation:
        updates = {}
        if identity['name'] and conversation.guest_name != identity['name']:
            updates['guest_name'] = identity['name']
        if identity.get('email') and conversation.guest_email != identity['email']:
            updates['guest_email'] = identity['email']
        if session_key and conversation.guest_session_key != session_key:
            updates['guest_session_key'] = session_key
        if updates:
            for key, value in updates.items():
                setattr(conversation, key, value)
            conversation.save(update_fields=[*updates.keys(), 'updated_at'])
        return conversation

    return SupportConversation.objects.create(
        guest_token=token,
        guest_session_key=session_key,
        guest_name=identity['name'],
        guest_email=identity.get('email', ''),
    )


def get_support_messages(conversation, request):
    viewer = request.user
    messages = list(conversation.messages.select_related('sender_user').order_by('created_at'))
    if viewer.is_authenticated and viewer.is_staff:
        SupportMessage.objects.filter(
            conversation=conversation,
            sender_type=SupportMessage.SENDER_CLIENT,
            is_read=False,
        ).update(is_read=True)
    elif viewer.is_authenticated and conversation.user_id == viewer.id:
        SupportMessage.objects.filter(
            conversation=conversation,
            sender_type=SupportMessage.SENDER_STAFF,
            is_read=False,
        ).update(is_read=True)
    elif not viewer.is_authenticated and conversation.guest_token == get_guest_token(request):
        SupportMessage.objects.filter(
            conversation=conversation,
            sender_type=SupportMessage.SENDER_STAFF,
            is_read=False,
        ).update(is_read=True)
    return messages


def get_open_support_conversations():
    return SupportConversation.objects.filter(
        status=SupportConversation.STATUS_OPEN,
    ).annotate(
        unread_count=Count(
            'messages',
            filter=Q(messages__is_read=False, messages__sender_type=SupportMessage.SENDER_CLIENT),
        ),
    ).select_related('user').order_by('-updated_at')


def get_support_unread_for_staff():
    return SupportMessage.objects.filter(
        sender_type=SupportMessage.SENDER_CLIENT,
        is_read=False,
        conversation__status=SupportConversation.STATUS_OPEN,
    ).count()
