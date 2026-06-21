from django.urls import reverse

from posts.models import Post
from shop.models import Product

ATTACHMENT_POST = 'post'
ATTACHMENT_PRODUCT = 'product'
ATTACHMENT_TYPES = (ATTACHMENT_POST, ATTACHMENT_PRODUCT)


def _avatar_url(user):
    if hasattr(user, 'profile') and user.profile.avatar:
        return user.profile.avatar.url
    return ''


def _post_image_url(post):
    photos = post.get_photos()
    if not photos:
        return ''
    first = photos[0]
    if hasattr(first, 'image') and first.image:
        return first.image.url
    if getattr(first, 'image', None):
        return first.image.url
    return ''


def _product_image_url(product):
    images = product.get_images()
    if not images:
        return ''
    first = images[0]
    if first.image:
        return first.image.url
    return ''


def resolve_attachment(attachment_type, attachment_id):
    """Проверка и данные для карточки. None — объект недоступен."""
    if attachment_type == ATTACHMENT_POST:
        try:
            post = Post.objects.select_related('author', 'author__profile').get(pk=attachment_id)
        except Post.DoesNotExist:
            return None
        if not post.is_public:
            return None
        preview = (post.content or '').strip()
        if len(preview) > 120:
            preview = preview[:117] + '…'
        return {
            'type': ATTACHMENT_POST,
            'id': post.id,
            'title': preview or 'Пост без текста',
            'subtitle': post.author.username,
            'image_url': _post_image_url(post),
            'url': reverse('post_detail', args=[post.id]),
            'badge': 'Пост',
        }

    if attachment_type == ATTACHMENT_PRODUCT:
        try:
            product = Product.objects.select_related('seller', 'seller__profile').get(
                pk=attachment_id,
                is_active=True,
            )
        except Product.DoesNotExist:
            return None
        return {
            'type': ATTACHMENT_PRODUCT,
            'id': product.id,
            'title': product.title,
            'subtitle': product.seller.username,
            'image_url': _product_image_url(product),
            'url': reverse('product_detail', args=[product.id]),
            'badge': 'Товар',
            'price': product.display_price,
        }

    return None


def get_message_attachment(message):
    if not message.attachment_type or not message.attachment_id:
        return None
    return resolve_attachment(message.attachment_type, message.attachment_id)


def attach_messages_attachments(messages):
    for msg in messages:
        msg.share_attachment = get_message_attachment(msg)


def message_preview_text(message):
    if message.attachment_type == ATTACHMENT_POST:
        caption = (message.text or '').strip()
        return caption or 'Пост'
    if message.attachment_type == ATTACHMENT_PRODUCT:
        caption = (message.text or '').strip()
        return caption or 'Товар'
    return (message.text or '').strip()


def serialize_attachment_for_api(message):
    data = get_message_attachment(message)
    if not data:
        return None
    return dict(data)
