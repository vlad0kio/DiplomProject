from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages as django_messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.db.models import Q, Max, Count
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from accounts.models import Profile
from friendships.models import Friendship
from .attachments import (
    ATTACHMENT_TYPES,
    attach_messages_attachments,
    message_preview_text,
    resolve_attachment,
    serialize_attachment_for_api,
)
from .models import Conversation, Message, GuestConversation
from .support_utils import (
    get_guest_conversations_for_recipient,
    get_guest_messages_for_conversation,
)
from .unread_utils import get_unread_messages_count


def _ensure_profile(user):
    try:
        user.profile = Profile.objects.get(user=user)
    except Profile.DoesNotExist:
        user.profile = Profile.objects.create(user=user)
    return user


def get_conversations_for_user(user):
    conversations = Conversation.objects.filter(
        participants=user
    ).annotate(
        last_message_time=Max('messages__created_at'),
        unread_count=Count(
            'messages',
            filter=Q(messages__is_read=False, messages__is_deleted=False)
            & ~Q(messages__sender=user),
        ),
    ).order_by('-last_message_time')

    for conv in conversations:
        conv.other_user = conv.get_other_participant(user)
        conv.last_message = conv.messages.filter(is_deleted=False).order_by('-created_at').first()
        if conv.last_message:
            conv.last_message.preview = message_preview_text(conv.last_message)
        _ensure_profile(conv.other_user)

    return conversations


def get_conversation_with_user(request, user_id):
    other_user = User.objects.get(id=user_id)
    _ensure_profile(other_user)

    conversation_obj = Conversation.objects.filter(
        participants=request.user
    ).filter(
        participants=other_user
    ).distinct().first()

    if not conversation_obj:
        conversation_obj = Conversation.objects.create()
        conversation_obj.participants.add(request.user, other_user)

    messages_list = Message.objects.filter(
        conversation=conversation_obj,
        is_deleted=False,
    ).select_related('sender').order_by('created_at')

    for msg in messages_list.filter(sender=other_user, is_read=False):
        msg.mark_as_read()

    attach_messages_attachments(messages_list)

    return conversation_obj, other_user, messages_list


def build_messages_context(request, active_user_id=None, active_guest_conversation_id=None):
    conversation_obj = None
    other_user = None
    messages_list = None
    guest_conversation = None
    guest_messages_list = None

    if active_user_id:
        conversation_obj, other_user, messages_list = get_conversation_with_user(
            request, active_user_id
        )

    if active_guest_conversation_id:
        guest_conversation = get_object_or_404(
            GuestConversation,
            pk=active_guest_conversation_id,
            recipient=request.user,
        )
        guest_messages_list = get_guest_messages_for_conversation(
            guest_conversation,
            viewer_user=request.user,
        )

    conversations = get_conversations_for_user(request.user)
    guest_conversations = get_guest_conversations_for_recipient(request.user)
    context = {
        'title': 'Сообщения',
        'conversations': conversations,
        'guest_conversations': guest_conversations,
        'unread_total': get_unread_messages_count(request.user),
        'active_user_id': active_user_id,
        'active_guest_conversation_id': active_guest_conversation_id,
    }

    if active_user_id:
        context.update({
            'title': f'Чат с {other_user.username}',
            'conversation': conversation_obj,
            'other_user': other_user,
            'chat_messages': messages_list,
        })

    if active_guest_conversation_id:
        context.update({
            'title': f'Гость: {guest_conversation.guest_name}',
            'guest_conversation': guest_conversation,
            'guest_chat_messages': guest_messages_list,
            'other_user': None,
        })

    return context


def _message_to_dict(msg, current_user):
    attachment = serialize_attachment_for_api(msg)
    return {
        'id': msg.id,
        'text': msg.text or '',
        'sender_id': msg.sender_id,
        'sender_username': msg.sender.username,
        'is_own': msg.sender_id == current_user.id,
        'created_at': msg.created_at.strftime('%H:%M'),
        'is_edited': msg.is_edited,
        'edited_at': msg.edited_at.strftime('%H:%M') if msg.edited_at else None,
        'has_attachment': bool(attachment),
        'attachment': attachment,
    }


def _get_friends_and_chat_users(user):
    """Друзья + собеседники из чатов (без дублей)."""
    seen = set()
    recipients = []

    friendships = Friendship.objects.filter(
        Q(user1=user) | Q(user2=user),
    ).select_related('user1__profile', 'user2__profile')

    for friendship in friendships:
        other = friendship.user2 if friendship.user1_id == user.id else friendship.user1
        if other.id in seen:
            continue
        seen.add(other.id)
        _ensure_profile(other)
        recipients.append({
            'id': other.id,
            'username': other.username,
            'avatar_url': other.profile.avatar.url if other.profile.avatar else '',
            'subtitle': 'друг',
        })

    conversations = Conversation.objects.filter(participants=user).prefetch_related(
        'participants__profile',
    )
    for conv in conversations:
        other = conv.get_other_participant(user)
        if not other or other.id in seen:
            continue
        seen.add(other.id)
        _ensure_profile(other)
        recipients.append({
            'id': other.id,
            'username': other.username,
            'avatar_url': other.profile.avatar.url if other.profile.avatar else '',
            'subtitle': 'переписка',
        })

    recipients.sort(key=lambda r: r['username'].lower())
    return recipients


def _create_message_with_attachment(request, other_user, attachment_type, attachment_id, text=''):
    attachment = resolve_attachment(attachment_type, attachment_id)
    if not attachment:
        return None, 'Публикация недоступна или удалена'

    conversation_obj = Conversation.objects.filter(
        participants=request.user,
    ).filter(
        participants=other_user,
    ).distinct().first()

    if not conversation_obj:
        conversation_obj = Conversation.objects.create()
        conversation_obj.participants.add(request.user, other_user)

    message = Message.objects.create(
        conversation=conversation_obj,
        sender=request.user,
        text=text,
        attachment_type=attachment_type,
        attachment_id=attachment_id,
    )
    conversation_obj.save()
    return message, None


def _get_user_message(request, message_id):
    return get_object_or_404(
        Message,
        id=message_id,
        sender=request.user,
        is_deleted=False,
        conversation__participants=request.user,
    )


@login_required
def unread_counts(request):
    return JsonResponse({
        'unread_messages_count': get_unread_messages_count(request.user),
        'unread_total': get_unread_messages_count(request.user),
    })


def messages_page(request):
    if request.user.is_authenticated:
        return render(request, 'messaging/messages.html', build_messages_context(request))

    from django.shortcuts import redirect
    from django.urls import reverse

    from .guest_utils import get_guest_identity, get_guest_token
    from .support_utils import get_guest_client_conversations, get_guest_client_unread_count

    identity = get_guest_identity(request)
    if not identity['name']:
        return redirect(f"{reverse('guest_identity')}?next={request.get_full_path()}")

    guest_token = get_guest_token(request)
    conversations = get_guest_client_conversations(guest_token)

    return render(request, 'messaging/guest_messages.html', {
        'conversations': conversations,
        'unread_total': get_guest_client_unread_count(guest_token),
        'guest_name': identity['name'],
    })


@login_required
def conversation(request, user_id):
    try:
        conversation_obj, other_user, messages_list = get_conversation_with_user(
            request, user_id
        )
        context = {
            'conversation': conversation_obj,
            'other_user': other_user,
            'chat_messages': messages_list,
        }

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return render(request, 'messaging/conversation.html', context)

        return render(
            request,
            'messaging/messages.html',
            build_messages_context(request, active_user_id=user_id),
        )

    except User.DoesNotExist:
        django_messages.error(request, 'Пользователь не найден')
        return redirect('messages')


@login_required
@require_POST
def send_message(request, user_id):
    try:
        other_user = User.objects.get(id=user_id)
        text = request.POST.get('text', '').strip()
        attachment_type = request.POST.get('attachment_type', '').strip()
        attachment_id_raw = request.POST.get('attachment_id', '').strip()

        if attachment_type:
            if attachment_type not in ATTACHMENT_TYPES:
                return JsonResponse({'success': False, 'error': 'Неверный тип вложения'})
            try:
                attachment_id = int(attachment_id_raw)
            except (TypeError, ValueError):
                return JsonResponse({'success': False, 'error': 'Неверный идентификатор'})
            message, error = _create_message_with_attachment(
                request, other_user, attachment_type, attachment_id, text,
            )
            if error:
                return JsonResponse({'success': False, 'error': error})
        else:
            if not text:
                return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

            conversation_obj = Conversation.objects.filter(
                participants=request.user,
            ).filter(
                participants=other_user,
            ).distinct().first()

            if not conversation_obj:
                conversation_obj = Conversation.objects.create()
                conversation_obj.participants.add(request.user, other_user)

            message = Message.objects.create(
                conversation=conversation_obj,
                sender=request.user,
                text=text,
            )
            conversation_obj.save()

        return JsonResponse({
            'success': True,
            **_message_to_dict(message, request.user),
            'message_id': message.id,
            'server_time': timezone.now().isoformat(),
        })

    except User.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Пользователь не найден'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Не удалось отправить сообщение'})


@login_required
def share_recipients(request):
    return JsonResponse({
        'success': True,
        'recipients': _get_friends_and_chat_users(request.user),
    })


@login_required
@require_POST
def share_in_message(request):
    try:
        recipient_id = request.POST.get('recipient_id', '').strip()
        attachment_type = request.POST.get('attachment_type', '').strip()
        attachment_id_raw = request.POST.get('attachment_id', '').strip()
        text = request.POST.get('text', '').strip()

        if attachment_type not in ATTACHMENT_TYPES:
            return JsonResponse({'success': False, 'error': 'Неверный тип публикации'})

        try:
            recipient_id = int(recipient_id)
            attachment_id = int(attachment_id_raw)
        except (TypeError, ValueError):
            return JsonResponse({'success': False, 'error': 'Неверные данные'})

        if recipient_id == request.user.id:
            return JsonResponse({'success': False, 'error': 'Нельзя отправить себе'})

        other_user = User.objects.get(pk=recipient_id)
        message, error = _create_message_with_attachment(
            request, other_user, attachment_type, attachment_id, text,
        )
        if error:
            return JsonResponse({'success': False, 'error': error})

        return JsonResponse({
            'success': True,
            'recipient_id': other_user.id,
            'recipient_username': other_user.username,
            'conversation_url': f'/messages/{other_user.id}/',
            **_message_to_dict(message, request.user),
            'message_id': message.id,
        })

    except User.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Пользователь не найден'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Не удалось отправить'})


@login_required
@require_POST
def edit_message(request, message_id):
    try:
        message = _get_user_message(request, message_id)
        if message.attachment_type:
            return JsonResponse({
                'success': False,
                'error': 'Сообщения с карточкой нельзя редактировать',
            })

        text = request.POST.get('text', '').strip()

        if not text:
            return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

        message.text = text
        message.edited_at = timezone.now()
        message.save()

        return JsonResponse({
            'success': True,
            **_message_to_dict(message, request.user),
            'server_time': timezone.now().isoformat(),
        })
    except Exception:
        return JsonResponse({'success': False, 'error': 'Не удалось выполнить действие'})


@login_required
@require_POST
def delete_message(request, message_id):
    try:
        message = _get_user_message(request, message_id)
        message.is_deleted = True
        message.save(update_fields=['is_deleted', 'updated_at'])

        return JsonResponse({'success': True, 'id': message.id})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Не удалось выполнить действие'})


@login_required
def sync_chat(request, conversation_id, last_message_id):
    """Новые, изменённые и удалённые сообщения с последней синхронизации."""
    try:
        conversation_obj = Conversation.objects.get(
            id=conversation_id,
            participants=request.user,
        )

        since_raw = request.GET.get('since', '')
        since_dt = parse_datetime(since_raw) if since_raw else None

        new_messages = Message.objects.filter(
            conversation=conversation_obj,
            id__gt=last_message_id,
            is_deleted=False,
        ).select_related('sender').order_by('created_at')

        other_user = conversation_obj.get_other_participant(request.user)
        for msg in new_messages.filter(sender=other_user):
            msg.mark_as_read()

        new_ids = {m.id for m in new_messages}
        changed_qs = Message.objects.filter(
            conversation=conversation_obj,
            updated_at__gt=since_dt,
        ).exclude(id__in=new_ids).select_related('sender') if since_dt else Message.objects.none()

        updated = []
        deleted = []
        for msg in changed_qs:
            if msg.is_deleted:
                deleted.append(msg.id)
            elif msg.edited_at:
                updated.append(_message_to_dict(msg, request.user))

        return JsonResponse({
            'success': True,
            'messages': [_message_to_dict(m, request.user) for m in new_messages],
            'updated': updated,
            'deleted': deleted,
            'server_time': timezone.now().isoformat(),
        })

    except Conversation.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Беседа не найдена'})


@login_required
def get_new_messages(request, conversation_id, last_message_id):
    """Совместимость: только новые сообщения."""
    return sync_chat(request, conversation_id, last_message_id)


@login_required
def start_conversation(request, user_id):
    try:
        User.objects.get(id=user_id)
        return redirect('conversation', user_id=user_id)
    except User.DoesNotExist:
        django_messages.error(request, 'Пользователь не найден')
        return redirect('messages')
