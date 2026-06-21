from django.db.models import Avg, Count

from .models import Review


def annotate_products(products):
    ids = [p.id for p in products]
    if not ids:
        return

    stats = {
        row['product_id']: row
        for row in Review.objects.filter(product_id__in=ids)
        .values('product_id')
        .annotate(avg_rating=Avg('rating'), reviews_count=Count('id'))
    }

    for product in products:
        row = stats.get(product.id, {})
        product.avg_rating = row.get('avg_rating')
        product.reviews_count = row.get('reviews_count', 0)


def attach_user_reviews(products, user):
    if not user or not user.is_authenticated:
        for product in products:
            product.user_review = None
        return

    ids = [p.id for p in products]
    if not ids:
        return

    reviews = {
        r.product_id: r
        for r in Review.objects.filter(product_id__in=ids, author=user)
    }
    for product in products:
        product.user_review = reviews.get(product.id)


def prepare_products(products, user):
    annotate_products(products)
    attach_user_reviews(products, user)
