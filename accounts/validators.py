from posts.media_utils import IMAGE_CONTENT_TYPES, MAX_IMAGE_SIZE


MAX_AVATAR_SIZE = 5 * 1024 * 1024


def validate_avatar(uploaded_file):
    content_type = getattr(uploaded_file, 'content_type', '') or ''
    if content_type not in IMAGE_CONTENT_TYPES and not content_type.startswith('image/'):
        return False, 'Аватар должен быть изображением (JPEG, PNG, WebP или GIF)'

    if uploaded_file.size > MAX_AVATAR_SIZE:
        return False, 'Размер файла не должен превышать 5 МБ'

    return True, None
