from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Profile

from .guest_utils import (
    get_guest_conversation_for_client,
    get_guest_identity,
    get_guest_token,
    guest_identity_required,
    set_guest_identity,
)
from .models import GuestConversation, GuestMessage
from .support_utils import (
    get_guest_messages_for_conversation,
    get_or_create_guest_conversation,
)
from .views import build_messages_context


def _ensure_profile(user):
    try:
        user.profile = Profile.objects.get(user=user)
    except Profile.DoesNotExist:
        user.profile = Profile.objects.create(user=user)
    return user


def guest_identity(request):
    next_url = request.GET.get('next') or request.POST.get('next') or '/'
    identity = get_guest_identity(request)

    if request.method == 'POST':
        name = (request.POST.get('guest_name') or '').strip()
        email = (request.POST.get('guest_email') or '').strip()
        if not name:
            return render(request, 'messaging/guest_identity.html', {
                'error': 'Введите имя, чтобы продолжить',
                'guest_name': name,
                'guest_email': email,
                'next_url': next_url,
            })
        set_guest_identity(request, name, email)
        return redirect(next_url)

    if identity['name'] and request.method == 'GET' and not request.GET.get('force'):
        return redirect(next_url)

    return render(request, 'messaging/guest_identity.html', {
        'guest_name': identity['name'],
        'guest_email': identity['email'],
        'next_url': next_url,
    })


@guest_identity_required
def guest_start_conversation(request, user_id):
    """Единственная точка входа в чат с мастером — с профиля. Дальше только секретный ключ."""
    if request.user.is_authenticated:
        return redirect('conversation', user_id=user_id)

    other_user = get_object_or_404(User, pk=user_id)
    _ensure_profile(other_user)
    conversation = get_or_create_guest_conversation(request, other_user)
    return redirect('guest_conversation', access_key=conversation.access_key)


@guest_identity_required
def guest_conversation(request, access_key):
    if request.user.is_authenticated:
        conversation = get_object_or_404(GuestConversation, access_key=access_key)
        return redirect('conversation', user_id=conversation.recipient_id)

    conversation = get_guest_conversation_for_client(request, access_key)
    other_user = conversation.recipient
    _ensure_profile(other_user)
    messages_list = get_guest_messages_for_conversation(
        conversation,
        guest_token=get_guest_token(request),
    )

    return render(request, 'messaging/guest_chat.html', {
        'other_user': other_user,
        'conversation': conversation,
        'chat_messages': messages_list,
        'guest_name': get_guest_identity(request)['name'],
    })


@guest_identity_required
@require_POST
def guest_send_message(request, access_key):
    if request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'Используйте обычный чат'}, status=400)

    conversation = get_guest_conversation_for_client(request, access_key)
    text = (request.POST.get('text') or '').strip()
    if not text:
        return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

    message = GuestMessage.objects.create(
        conversation=conversation,
        sender_is_guest=True,
        text=text,
    )
    conversation.save(update_fields=['updated_at'])

    return JsonResponse({
        'success': True,
        'id': message.id,
        'text': message.text,
        'is_own': True,
        'created_at': message.created_at.strftime('%H:%M'),
        'sender_label': get_guest_identity(request)['name'],
    })


@login_required
def guest_conversation_reply(request, conversation_id):
    conversation = get_object_or_404(
        GuestConversation,
        pk=conversation_id,
        recipient=request.user,
    )
    _ensure_profile(conversation.recipient)
    messages_list = get_guest_messages_for_conversation(conversation, viewer_user=request.user)

    partial_context = {
        'guest_conversation': conversation,
        'guest_chat_messages': messages_list,
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'messaging/partials/guest_conversation.html', partial_context)

    return render(
        request,
        'messaging/messages.html',
        build_messages_context(request, active_guest_conversation_id=conversation_id),
    )


@login_required
@require_POST
def guest_reply_send(request, conversation_id):
    conversation = get_object_or_404(
        GuestConversation,
        pk=conversation_id,
        recipient=request.user,
    )
    text = (request.POST.get('text') or '').strip()
    if not text:
        return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

    message = GuestMessage.objects.create(
        conversation=conversation,
        sender_is_guest=False,
        sender_user=request.user,
        text=text,
    )
    conversation.save(update_fields=['updated_at'])

    return JsonResponse({
        'success': True,
        'id': message.id,
        'text': message.text,
        'is_own': True,
        'created_at': message.created_at.strftime('%H:%M'),
    })


@login_required
def guest_sync_chat(request, conversation_id, last_message_id):
    conversation = get_object_or_404(
        GuestConversation,
        pk=conversation_id,
        recipient=request.user,
    )
    new_messages = GuestMessage.objects.filter(
        conversation=conversation,
        id__gt=last_message_id,
    ).select_related('sender_user').order_by('created_at')

    for msg in new_messages.filter(sender_is_guest=True, is_read=False):
        msg.is_read = True
        msg.save(update_fields=['is_read'])

    return JsonResponse({
        'success': True,
        'messages': [
            {
                'id': m.id,
                'text': m.text,
                'is_own': not m.sender_is_guest,
                'created_at': m.created_at.strftime('%H:%M'),
                'sender_label': conversation.guest_name if m.sender_is_guest else request.user.username,
            }
            for m in new_messages
        ],
    })


def guest_client_sync(request, access_key, last_message_id):
    if request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'Forbidden'}, status=403)

    conversation = get_guest_conversation_for_client(request, access_key)
    new_messages = GuestMessage.objects.filter(
        conversation=conversation,
        id__gt=last_message_id,
    ).select_related('sender_user').order_by('created_at')

    for msg in new_messages.filter(sender_is_guest=False, is_read=False):
        msg.is_read = True
        msg.save(update_fields=['is_read'])

    return JsonResponse({
        'success': True,
        'messages': [
            {
                'id': m.id,
                'text': m.text,
                'is_own': m.sender_is_guest,
                'created_at': m.created_at.strftime('%H:%M'),
                'sender_label': get_guest_identity(request)['name'] if m.sender_is_guest else conversation.recipient.username,
            }
            for m in new_messages
        ],
    })
