from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from moderation.decorators import staff_required
from moderation.nav_utils import build_moderation_context

from .guest_utils import get_guest_identity, get_guest_token, guest_identity_required, set_guest_identity
from .models import SupportConversation, SupportMessage
from .support_utils import (
    get_open_support_conversations,
    get_or_create_support_conversation,
    get_support_messages,
    get_support_unread_for_staff,
)


def _base_template(request):
    return 'base_auth.html' if request.user.is_authenticated else 'base_guest.html'


@guest_identity_required
def support_chat(request):
    if request.method == 'POST' and not request.user.is_authenticated:
        name = (request.POST.get('guest_name') or '').strip()
        email = (request.POST.get('guest_email') or '').strip()
        if name:
            set_guest_identity(request, name, email)

    conversation = get_or_create_support_conversation(request)
    messages_list = get_support_messages(conversation, request)

    return render(request, 'messaging/support_chat.html', {
        'conversation': conversation,
        'chat_messages': messages_list,
        'guest_name': get_guest_identity(request)['name'],
        'base_template': _base_template(request),
    })


@require_POST
def support_send(request):
    if not request.user.is_authenticated:
        identity = get_guest_identity(request)
        if not identity['name']:
            return JsonResponse({'success': False, 'error': 'Укажите имя'}, status=400)

    conversation = get_or_create_support_conversation(request)
    if conversation.status == SupportConversation.STATUS_CLOSED:
        if request.user.is_authenticated:
            conversation = SupportConversation.objects.create(user=request.user)
        else:
            identity = get_guest_identity(request)
            conversation = SupportConversation.objects.create(
                guest_token=get_guest_token(request),
                guest_session_key=getattr(request.session, 'session_key', '') or '',
                guest_name=identity['name'],
                guest_email=identity['email'],
            )

    text = (request.POST.get('text') or '').strip()
    if not text:
        return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

    message = SupportMessage.objects.create(
        conversation=conversation,
        sender_type=SupportMessage.SENDER_CLIENT,
        sender_user=request.user if request.user.is_authenticated else None,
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


def support_sync(request, conversation_id, last_message_id):
    conversation = get_object_or_404(SupportConversation, pk=conversation_id)

    if request.user.is_authenticated:
        if conversation.user_id != request.user.id and not request.user.is_staff:
            return JsonResponse({'success': False, 'error': 'Forbidden'}, status=403)
    else:
        if conversation.guest_token != get_guest_token(request):
            return JsonResponse({'success': False, 'error': 'Forbidden'}, status=403)

    new_messages = SupportMessage.objects.filter(
        conversation=conversation,
        id__gt=last_message_id,
    ).select_related('sender_user').order_by('created_at')

    is_staff = request.user.is_authenticated and request.user.is_staff
    for msg in new_messages:
        if is_staff and msg.sender_type == SupportMessage.SENDER_CLIENT and not msg.is_read:
            msg.is_read = True
            msg.save(update_fields=['is_read'])
        elif not is_staff and msg.sender_type == SupportMessage.SENDER_STAFF and not msg.is_read:
            msg.is_read = True
            msg.save(update_fields=['is_read'])

    return JsonResponse({
        'success': True,
        'messages': [
            {
                'id': m.id,
                'text': m.text,
                'is_own': (
                    m.sender_type == SupportMessage.SENDER_STAFF
                    if is_staff
                    else m.sender_type == SupportMessage.SENDER_CLIENT
                ),
                'created_at': m.created_at.strftime('%H:%M'),
                'sender_label': (
                    (m.sender_user.username if m.sender_user else 'Поддержка')
                    if m.sender_type == SupportMessage.SENDER_STAFF
                    else conversation.client_display
                ),
            }
            for m in new_messages
        ],
        'status': conversation.status,
    })


@staff_required
def support_staff_list(request):
    conversations = get_open_support_conversations()
    return render(request, 'messaging/support_staff_list.html', {
        **build_moderation_context(request, 'support'),
        'conversations': conversations,
        'unread_total': get_support_unread_for_staff(),
    })


@staff_required
def support_staff_chat(request, conversation_id):
    conversation = get_object_or_404(SupportConversation, pk=conversation_id)
    messages_list = get_support_messages(conversation, request)

    if not conversation.assigned_to:
        conversation.assigned_to = request.user
        conversation.save(update_fields=['assigned_to', 'updated_at'])

    return render(request, 'messaging/support_staff_chat.html', {
        'conversation': conversation,
        'chat_messages': messages_list,
    })


@staff_required
@require_POST
def support_staff_send(request, conversation_id):
    conversation = get_object_or_404(SupportConversation, pk=conversation_id)
    text = (request.POST.get('text') or '').strip()
    if not text:
        return JsonResponse({'success': False, 'error': 'Сообщение не может быть пустым'})

    message = SupportMessage.objects.create(
        conversation=conversation,
        sender_type=SupportMessage.SENDER_STAFF,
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


@staff_required
@require_POST
def support_staff_close(request, conversation_id):
    conversation = get_object_or_404(SupportConversation, pk=conversation_id)
    conversation.status = SupportConversation.STATUS_CLOSED
    conversation.save(update_fields=['status', 'updated_at'])
    return redirect('support_staff_list')
