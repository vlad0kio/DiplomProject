import re

from django.utils.text import slugify


HASHTAG_RE = re.compile(r'^[a-zA-Zа-яёА-ЯЁ0-9_]{2,80}$')


def normalize_hashtag(raw, fallback_title=''):
    tag = (raw or '').strip().lstrip('#')
    tag = re.sub(r'\s+', '', tag)
    if not tag and fallback_title:
        tag = slugify(fallback_title, allow_unicode=True).replace('-', '')
    if not tag and fallback_title:
        tag = re.sub(r'[^\wа-яёА-ЯЁ]', '', fallback_title, flags=re.IGNORECASE)[:80]
    return tag.lower()[:80]


def validate_hashtag(tag):
    if not tag or len(tag) < 2:
        return False, 'Хештег должен содержать минимум 2 символа'
    if not HASHTAG_RE.match(tag):
        return False, 'Хештег может содержать только буквы, цифры и _'
    return True, ''


def festival_posts_queryset(festival):
    from posts.models import Post

    if not festival.hashtag:
        return Post.objects.none()
    needle = f'#{festival.hashtag}'
    return (
        Post.objects.filter(is_public=True, content__icontains=needle)
        .select_related('author', 'author__profile')
        .prefetch_related('images')
        .order_by('-created_at')
    )


def default_festival_form_data():
    return {
        'title': '',
        'hashtag': '',
        'description': '',
        'event_type': '',
        'location': '',
        'start_date': '',
        'end_date': '',
        'organizer_type': '',
        'organizer_name': '',
        'community_name': '',
        'community_user_id': '',
        'message': '',
        'guest_name': '',
        'guest_email': '',
        'is_published': '',
    }


def parse_festival_form(post_data, files=None):
    from .models import Festival

    files = files or {}
    title = (post_data.get('title') or '').strip()
    description = (post_data.get('description') or '').strip()
    event_type = (post_data.get('event_type') or Festival.TYPE_OFFLINE).strip()
    location = (post_data.get('location') or '').strip()
    hashtag_raw = (post_data.get('hashtag') or '').strip()
    organizer_type = (post_data.get('organizer_type') or Festival.ORGANIZER_ADMIN).strip()
    organizer_name = (post_data.get('organizer_name') or '').strip()
    start_date = post_data.get('start_date') or None
    end_date = post_data.get('end_date') or None
    is_published = post_data.get('is_published') == 'on'
    community_user_id = post_data.get('community_user_id') or ''

    errors = []
    if not title:
        errors.append('Укажите название')
    if not description:
        errors.append('Укажите описание')
    if event_type not in dict(Festival.EVENT_TYPE_CHOICES):
        errors.append('Неверный формат фестиваля')
    if event_type == Festival.TYPE_OFFLINE and not location:
        errors.append('Для очного фестиваля укажите место проведения')
    if not start_date:
        errors.append('Укажите дату начала')

    hashtag = normalize_hashtag(hashtag_raw, title)
    ok, err = validate_hashtag(hashtag)
    if not ok:
        errors.append(err)

    community_user = None
    if community_user_id:
        from django.contrib.auth.models import User
        try:
            community_user = User.objects.get(pk=int(community_user_id))
        except (TypeError, ValueError, User.DoesNotExist):
            errors.append('Пользователь сообщества не найден')

    data = {
        'title': title,
        'description': description,
        'event_type': event_type,
        'location': location if event_type == Festival.TYPE_OFFLINE else '',
        'hashtag': hashtag,
        'organizer_type': organizer_type,
        'organizer_name': organizer_name,
        'start_date': start_date or None,
        'end_date': end_date or None,
        'is_published': is_published,
        'community_user': community_user,
        'cover_image': files.get('cover_image'),
    }
    return data, errors


def parse_proposal_form(post_data, files=None):
    from .models import Festival

    files = files or {}
    title = (post_data.get('title') or '').strip()
    description = (post_data.get('description') or '').strip()
    event_type = (post_data.get('event_type') or Festival.TYPE_OFFLINE).strip()
    location = (post_data.get('location') or '').strip()
    hashtag_raw = (post_data.get('hashtag') or '').strip()
    organizer_type = (post_data.get('organizer_type') or Festival.ORGANIZER_COMMUNITY).strip()
    organizer_name = (post_data.get('organizer_name') or '').strip()
    community_name = (post_data.get('community_name') or '').strip()
    message = (post_data.get('message') or '').strip()
    start_date = post_data.get('start_date') or post_data.get('proposed_start') or None
    end_date = post_data.get('end_date') or post_data.get('proposed_end') or None

    errors = []
    if not title:
        errors.append('Укажите название')
    if not description:
        errors.append('Укажите описание')
    if event_type not in dict(Festival.EVENT_TYPE_CHOICES):
        errors.append('Неверный формат фестиваля')
    if event_type == Festival.TYPE_OFFLINE and not location:
        errors.append('Для очного фестиваля укажите место проведения')
    if not start_date:
        errors.append('Укажите дату начала')
    if organizer_type not in dict(Festival.ORGANIZER_CHOICES):
        errors.append('Неверный тип организатора')

    hashtag = normalize_hashtag(hashtag_raw, title)
    ok, err = validate_hashtag(hashtag)
    if not ok:
        errors.append(err)

    if organizer_type == Festival.ORGANIZER_COMMUNITY and not (organizer_name or community_name):
        errors.append('Укажите название сообщества или организатора')

    data = {
        'title': title,
        'description': description,
        'event_type': event_type,
        'location': location if event_type == Festival.TYPE_OFFLINE else '',
        'hashtag': hashtag,
        'organizer_type': organizer_type,
        'organizer_name': organizer_name,
        'community_name': community_name,
        'proposed_start': start_date or None,
        'proposed_end': end_date or None,
        'message': message,
        'cover_image': files.get('cover_image'),
    }
    return data, errors


def create_festival_from_proposal(proposal, created_by):
    from .models import Festival

    festival = Festival(
        title=proposal.title,
        description=proposal.description,
        event_type=proposal.event_type or Festival.TYPE_OFFLINE,
        location=proposal.location or '',
        hashtag=proposal.hashtag or normalize_hashtag('', proposal.title),
        start_date=proposal.proposed_start,
        end_date=proposal.proposed_end,
        organizer_type=proposal.organizer_type or Festival.ORGANIZER_COMMUNITY,
        organizer_name=proposal.organizer_name or proposal.community_name or '',
        community_user=proposal.user if proposal.organizer_type == Festival.ORGANIZER_COMMUNITY else None,
        created_by=created_by,
        is_published=True,
    )
    if proposal.cover_image:
        festival.cover_image = proposal.cover_image
    festival.save()
    return festival

