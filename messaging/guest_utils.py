import re
import uuid

from django.conf import settings

GUEST_TOKEN_COOKIE = 'woody_guest_token'
GUEST_TOKEN_MAX_AGE = 365 * 24 * 60 * 60
GUEST_NAME_KEY = 'guest_display_name'
GUEST_EMAIL_KEY = 'guest_email'
TOKEN_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    re.IGNORECASE,
)


def ensure_session(request):
    if not request.session.session_key:
        request.session.create()


def _is_valid_token(value):
    return bool(value and TOKEN_RE.match(value))


def get_guest_token(request):
    """Постоянный идентификатор гостя в этом браузере (cookie)."""
    if getattr(request, 'guest_token', None):
        return request.guest_token

    token = (request.COOKIES.get(GUEST_TOKEN_COOKIE) or '').strip()
    if _is_valid_token(token):
        request.guest_token = token
        return token

    token = str(uuid.uuid4())
    request.guest_token = token
    request.guest_token_needs_cookie = True
    return token


def apply_guest_token_cookie(request, response):
    token = getattr(request, 'guest_token', None)
    if not token:
        return response
    needs_cookie = getattr(request, 'guest_token_needs_cookie', False)
    if needs_cookie or request.COOKIES.get(GUEST_TOKEN_COOKIE) != token:
        response.set_cookie(
            GUEST_TOKEN_COOKIE,
            token,
            max_age=GUEST_TOKEN_MAX_AGE,
            httponly=True,
            samesite='Lax',
            secure=getattr(settings, 'SESSION_COOKIE_SECURE', False),
        )
    return response


def get_guest_session_key(request):
    """Обратная совместимость."""
    return get_guest_token(request)


def _load_guest_client(token):
    from .models import GuestClient

    return GuestClient.objects.filter(token=token).first()


def get_guest_identity(request):
    name = (request.session.get(GUEST_NAME_KEY) or '').strip()
    email = (request.session.get(GUEST_EMAIL_KEY) or '').strip()
    if name:
        return {'name': name, 'email': email}

    client = _load_guest_client(get_guest_token(request))
    if client and client.name:
        ensure_session(request)
        request.session[GUEST_NAME_KEY] = client.name
        request.session[GUEST_EMAIL_KEY] = client.email or ''
        request.session.modified = True
        return {'name': client.name, 'email': client.email or ''}

    return {'name': '', 'email': ''}


def set_guest_identity(request, name, email=''):
    ensure_session(request)
    name = name.strip()[:120]
    email = email.strip()[:254]
    request.session[GUEST_NAME_KEY] = name
    request.session[GUEST_EMAIL_KEY] = email
    request.session.modified = True

    from .models import GuestClient, GuestConversation, SupportConversation

    token = get_guest_token(request)
    GuestClient.objects.update_or_create(
        token=token,
        defaults={'name': name, 'email': email},
    )
    GuestConversation.objects.filter(guest_token=token).update(
        guest_name=name,
        guest_email=email,
    )
    SupportConversation.objects.filter(guest_token=token).update(
        guest_name=name,
        guest_email=email,
    )


def guest_owns_conversation(request, conversation):
    return conversation.guest_token == get_guest_token(request)


def get_guest_conversation_for_client(request, access_key):
    from django.shortcuts import get_object_or_404

    from .models import GuestConversation

    return get_object_or_404(
        GuestConversation.objects.select_related('recipient', 'recipient__profile'),
        access_key=access_key,
        guest_token=get_guest_token(request),
    )


def guest_identity_required(view_func):
    """Редирект на форму идентификации, если гость не указал имя."""
    from functools import wraps
    from django.shortcuts import redirect
    from django.urls import reverse

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if request.user.is_authenticated:
            return view_func(request, *args, **kwargs)
        identity = get_guest_identity(request)
        if not identity['name']:
            next_url = request.get_full_path()
            return redirect(f"{reverse('guest_identity')}?next={next_url}")
        return view_func(request, *args, **kwargs)

    return wrapper
