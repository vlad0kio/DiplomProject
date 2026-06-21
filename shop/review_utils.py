from django.apps import apps


def notify_for_review(review):
    Notification = apps.get_model('core', 'Notification')
    product = review.product
    seller = product.seller
    if seller.id == review.author_id:
        return

    Notification.objects.create(
        user=seller,
        notification_type='system',
        message=f'{review.author.username} оставил(а) отзыв на товар «{product.title}»',
        related_object_id=product.id,
        related_object_type='product',
    )
