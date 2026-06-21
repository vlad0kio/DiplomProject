from decimal import Decimal, InvalidOperation

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse, Http404
from django.views.decorators.http import require_POST, require_http_methods
from django.template.loader import render_to_string
from friendships.follow_utils import get_following_feed_state, get_following_user_ids
from .models import Product, ProductImage, Review
from .currency import CURRENCY_RUB, CURRENCY_CHOICES
from .product_utils import prepare_products, annotate_products, attach_user_reviews
from .review_utils import notify_for_review
from .validators import validate_product_image, MAX_PRODUCT_IMAGES

PRODUCTS_PER_PAGE = 10


def _parse_price(raw):
    raw = (raw or '').strip().replace(',', '.')
    if not raw:
        return None, None
    try:
        value = Decimal(raw)
        if value < 0:
            return None, 'Цена не может быть отрицательной'
        return value, None
    except InvalidOperation:
        return None, 'Некорректная цена'


def _parse_currency(raw):
    raw = (raw or CURRENCY_RUB).strip().upper()
    allowed = {c[0] for c in CURRENCY_CHOICES}
    if raw not in allowed:
        return CURRENCY_RUB
    return raw


def _save_product_images(product, files):
    for order, uploaded in enumerate(files[:MAX_PRODUCT_IMAGES]):
        ok, err = validate_product_image(uploaded)
        if not ok:
            raise ValueError(err)
        ProductImage.objects.create(product=product, image=uploaded, order=order)


def _product_feed_scope(request):
    scope = (request.GET.get('scope') or 'all').strip().lower()
    return 'following' if scope == 'following' else 'all'


@login_required
def product_feed(request):
    scope = _product_feed_scope(request)
    following_feed_state = None
    products_qs = (
        Product.objects.filter(is_active=True)
        .select_related('seller', 'seller__profile')
        .prefetch_related('images')
    )

    if scope == 'following':
        following_feed_state = get_following_feed_state(request.user, 'product')
        following_ids = get_following_user_ids(request.user)
        if following_ids:
            products_qs = products_qs.filter(seller_id__in=following_ids)
        else:
            products_qs = products_qs.none()

    products_qs = products_qs.order_by('-created_at')

    paginator = Paginator(products_qs, PRODUCTS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    prepare_products(page_obj, request.user)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        html = render_to_string(
            'shop/partials/product_feed_list.html',
            {'products': page_obj, 'user': request.user},
            request=request,
        )
        return JsonResponse({
            'success': True,
            'html': html,
            'has_next': page_obj.has_next(),
            'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
        })

    return render(request, 'shop/product_feed.html', {
        'products': page_obj,
        'has_next': page_obj.has_next(),
        'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
        'feed_scope': scope,
        'following_feed_state': following_feed_state,
    })


def product_detail(request, product_id):
    product = get_object_or_404(
        Product.objects.select_related('seller', 'seller__profile').prefetch_related('images'),
        pk=product_id,
    )
    if not product.is_active and request.user != product.seller:
        raise Http404

    prepare_products([product], request.user)
    reviews = (
        Review.objects.filter(product=product)
        .select_related('author', 'author__profile')
        .order_by('-created_at')[:50]
    )

    return render(request, 'shop/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'is_owner': request.user.is_authenticated and request.user == product.seller,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def product_create(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        price, price_err = _parse_price(request.POST.get('price'))
        currency = _parse_currency(request.POST.get('currency'))
        files = request.FILES.getlist('images')

        if not title:
            messages.error(request, 'Укажите название товара')
        elif price_err:
            messages.error(request, price_err)
        else:
            try:
                product = Product.objects.create(
                    seller=request.user,
                    title=title[:200],
                    description=description,
                    price=price,
                    currency=currency,
                )
                if files:
                    _save_product_images(product, files)
                elif request.FILES.get('image'):
                    ok, err = validate_product_image(request.FILES['image'])
                    if not ok:
                        product.delete()
                        messages.error(request, err)
                        return redirect('product_create')
                    product.image = request.FILES['image']
                    product.save(update_fields=['image'])
                messages.success(request, 'Товар опубликован')
                return redirect('product_detail', product_id=product.id)
            except ValueError as e:
                messages.error(request, str(e))

    return render(request, 'shop/product_form.html', {
        'form_title': 'Новый товар',
        'submit_label': 'Опубликовать',
        'currency_choices': CURRENCY_CHOICES,
        'selected_currency': CURRENCY_RUB,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def product_edit(request, product_id):
    product = get_object_or_404(Product, pk=product_id, seller=request.user)

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        price, price_err = _parse_price(request.POST.get('price'))
        currency = _parse_currency(request.POST.get('currency'))
        files = request.FILES.getlist('images')

        if not title:
            messages.error(request, 'Укажите название товара')
        elif price_err:
            messages.error(request, price_err)
        else:
            product.title = title[:200]
            product.description = description
            product.price = price
            product.currency = currency
            product.is_active = request.POST.get('is_active') == '1'
            product.save()

            if files:
                product.images.all().delete()
                product.image = None
                try:
                    _save_product_images(product, files)
                    product.save(update_fields=['image'])
                except ValueError as e:
                    messages.error(request, str(e))
                    return redirect('product_edit', product_id=product.id)

            messages.success(request, 'Товар обновлён')
            return redirect('product_detail', product_id=product.id)

    return render(request, 'shop/product_form.html', {
        'product': product,
        'form_title': 'Редактировать товар',
        'submit_label': 'Сохранить',
        'currency_choices': CURRENCY_CHOICES,
        'selected_currency': product.currency,
    })


@login_required
@require_POST
def product_delete(request, product_id):
    product = get_object_or_404(Product, pk=product_id, seller=request.user)
    product.delete()
    messages.success(request, 'Товар удалён')
    return redirect('product_feed')


@login_required
@require_POST
def add_review(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    if product.seller_id == request.user.id:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'Нельзя оставить отзыв на свой товар'})
        messages.error(request, 'Нельзя оставить отзыв на свой товар')
        return redirect('product_detail', product_id=product.id)

    try:
        rating = int(request.POST.get('rating', 0))
    except (TypeError, ValueError):
        rating = 0

    text = request.POST.get('text', '').strip()
    if rating < 1 or rating > 5:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'error': 'Выберите оценку от 1 до 5'})
        messages.error(request, 'Выберите оценку от 1 до 5')
        return redirect('product_detail', product_id=product.id)

    review, created = Review.objects.update_or_create(
        product=product,
        author=request.user,
        defaults={'rating': rating, 'text': text},
    )
    if created:
        notify_for_review(review)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        annotate_products([product])
        attach_user_reviews([product], request.user)
        return JsonResponse({
            'success': True,
            'avg_rating': float(product.avg_rating) if product.avg_rating else None,
            'reviews_count': product.reviews_count,
            'rating': rating,
            'text': text,
        })

    messages.success(request, 'Отзыв сохранён')
    return redirect('product_detail', product_id=product.id)
