IMAGE_CONTENT_TYPES = {
    'image/jpeg',
    'image/png',
    'image/webp',
    'image/gif',
}

VIDEO_CONTENT_TYPES = {
    'video/mp4',
    'video/webm',
    'video/quicktime',
    'video/x-msvideo',
}

ALLOWED_MEDIA_TYPES = IMAGE_CONTENT_TYPES | VIDEO_CONTENT_TYPES

MAX_MEDIA_PER_POST = 10
MAX_IMAGE_SIZE = 10 * 1024 * 1024
MAX_VIDEO_SIZE = 50 * 1024 * 1024


def detect_media_type(uploaded_file):
    content_type = getattr(uploaded_file, 'content_type', '') or ''
    if content_type in VIDEO_CONTENT_TYPES or content_type.startswith('video/'):
        return 'video'
    return 'image'


def validate_media_file(uploaded_file):
    content_type = getattr(uploaded_file, 'content_type', '') or ''
    size = uploaded_file.size

    if content_type not in ALLOWED_MEDIA_TYPES and not (
        content_type.startswith('image/') or content_type.startswith('video/')
    ):
        return False, 'Неподдерживаемый формат файла'

    media_type = detect_media_type(uploaded_file)
    if media_type == 'video':
        if size > MAX_VIDEO_SIZE:
            return False, 'Видео не больше 50 МБ'
    elif size > MAX_IMAGE_SIZE:
        return False, 'Фото не больше 10 МБ'

    return True, media_type
