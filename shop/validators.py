from posts.media_utils import MAX_IMAGE_SIZE, IMAGE_CONTENT_TYPES


MAX_PRODUCT_IMAGES = 8


def validate_product_image(uploaded_file):
    content_type = getattr(uploaded_file, 'content_type', '') or ''
    if content_type not in IMAGE_CONTENT_TYPES and not content_type.startswith('image/'):
        return False, 'Допустимы только изображения (JPEG, PNG, WebP, GIF)'
    if uploaded_file.size > MAX_IMAGE_SIZE:
        return False, 'Изображение не должно превышать 10 МБ'
    return True, ''
