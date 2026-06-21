from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth import login, logout as auth_logout, authenticate
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from posts.models import Post, Like, Comment
from posts.views import POSTS_PER_PAGE
from posts.comment_utils import attach_comment_threads, attach_recent_comments
from shop.models import Product
from shop.product_utils import prepare_products
from friendships.follow_utils import is_following
from friendships.models import FriendRequest, Friendship
from .models import Profile
from .form_helpers import bind_post, bind_post_checked
from .profile_helpers import apply_avatar_update, apply_shop_update, yandex_maps_api_key

REGISTER_FIELDS = ('username', 'email', 'password1', 'password2')


def _register_response(request, error):
    return render(request, 'accounts/register.html', {
        'error': error,
        'form': bind_post(request, *REGISTER_FIELDS),
    })


def register(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if not username or not email or not password1 or not password2:
            return _register_response(request, 'Все поля обязательны')

        if len(password1) < 8:
            return _register_response(request, 'Пароль должен содержать минимум 8 символов')

        if password1 != password2:
            return _register_response(request, 'Пароли не совпадают')

        if User.objects.filter(username=username).exists():
            return _register_response(request, 'Пользователь с таким именем уже существует')

        if User.objects.filter(email=email).exists():
            return _register_response(request, 'Пользователь с таким email уже существует')

        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password1
            )

            login(request, user)
            messages.success(request, f'Аккаунт {username} создан!')
            return redirect('feed')

        except Exception as e:
            return _register_response(request, 'Не удалось создать аккаунт. Попробуйте позже.')

    return render(request, 'accounts/register.html', {'form': {}})


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('feed')
        return render(request, 'accounts/login.html', {
            'error': 'Неверное имя пользователя или пароль',
            'form': bind_post(request, 'username'),
            'remember': bind_post_checked(request, 'remember'),
        })

    return render(request, 'accounts/login.html', {'form': {}, 'remember': False})


def logout_view(request):
    auth_logout(request)
    return redirect('login')


def profile(request, username):
    try:
        user = User.objects.get(username=username)
        is_own_profile = request.user.is_authenticated and (user == request.user)
        is_guest_viewer = not request.user.is_authenticated

        user_posts = Post.objects.filter(author=user).prefetch_related('images').order_by('-created_at')

        paginator = Paginator(user_posts, POSTS_PER_PAGE)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)

        for post in page_obj:
            post.likes_count = Like.objects.filter(post=post).count()
            post.comments_count = Comment.objects.filter(post=post).count()
            if request.user.is_authenticated:
                post.is_liked = Like.objects.filter(post=post, user=request.user).exists()
            else:
                post.is_liked = False

        attach_comment_threads(page_obj)
        attach_recent_comments(page_obj, limit=15)

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            if is_guest_viewer:
                return JsonResponse({'success': False, 'error': 'Требуется авторизация'}, status=401)
            chunk_context = {
                'posts': page_obj,
                'profile_user': user,
            }
            return JsonResponse({
                'success': True,
                'grid_html': render_to_string(
                    'accounts/partials/profile_grid_cells.html',
                    chunk_context,
                    request=request,
                ),
                'templates_html': render_to_string(
                    'accounts/partials/profile_post_templates.html',
                    chunk_context,
                    request=request,
                ),
                'has_next': page_obj.has_next(),
                'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
            })

        friends_count = Friendship.objects.filter(
            Q(user1=user) | Q(user2=user)
        ).count()
        posts_count = user_posts.count()

        profile_products_qs = (
            Product.objects.filter(seller=user, is_active=True)
            .prefetch_related('images')
            .order_by('-created_at')
        )
        profile_products = list(profile_products_qs[:12])
        prepare_products(profile_products, request.user if request.user.is_authenticated else None)
        products_count = profile_products_qs.count()

        is_friend = False
        friend_request_sent = False
        is_following_user = False
        if request.user.is_authenticated and not is_own_profile:
            is_friend = Friendship.objects.filter(
                (Q(user1=request.user) & Q(user2=user)) |
                (Q(user1=user) & Q(user2=request.user))
            ).exists()
            friend_request_sent = FriendRequest.objects.filter(
                from_user=request.user,
                to_user=user,
                status='pending'
            ).exists()
            is_following_user = is_following(request.user, user)

        context = {
            'profile_user': user,
            'is_own_profile': is_own_profile,
            'is_guest_viewer': is_guest_viewer,
            'posts': page_obj,
            'page_obj': page_obj,
            'has_next': page_obj.has_next(),
            'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
            'posts_count': posts_count,
            'friends_count': friends_count,
            'is_friend': is_friend,
            'friend_request_sent': friend_request_sent,
            'is_following_user': is_following_user,
            'yandex_maps_api_key': yandex_maps_api_key(),
            'shop_form': {},
            'profile_products': profile_products,
            'products_count': products_count,
        }

        return render(request, 'accounts/profile.html', context)

    except User.DoesNotExist:
        return render(request, 'core/user_not_found.html', {
            'username': username,
            'title': 'Пользователь не найден'
        })


def _profile_form_defaults(user):
    profile = user.profile
    return {
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'bio': profile.bio or '',
        'location': profile.location or '',
        'shop_name': profile.shop_name or '',
        'shop_address': profile.shop_address or '',
        'shop_latitude': profile.shop_latitude,
        'shop_longitude': profile.shop_longitude,
    }


@login_required
@require_POST
def profile_update(request):
    user = request.user
    if not hasattr(user, 'profile'):
        Profile.objects.create(user=user)

    profile = user.profile
    section = request.POST.get('section', '')
    errors = []

    if section in ('avatar', 'all'):
        errors.extend(apply_avatar_update(profile, request.POST, request.FILES))

    if section in ('shop', 'all'):
        errors.extend(apply_shop_update(profile, request.POST))

    if errors:
        for message in errors:
            messages.error(request, message)
    else:
        profile.save()
        if section == 'avatar':
            messages.success(request, 'Фото профиля обновлено')
        elif section == 'shop':
            messages.success(request, 'Местоположение магазина сохранено')
        else:
            messages.success(request, 'Профиль обновлён')

    return redirect('profile', username=user.username)


@login_required
def settings(request):
    user = request.user
    if not hasattr(user, 'profile'):
        Profile.objects.create(user=user)

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        bio = request.POST.get('bio', '').strip()
        location = request.POST.get('location', '').strip()

        form = bind_post(
            request,
            'email', 'first_name', 'last_name', 'bio', 'location',
            'shop_name', 'shop_address', 'shop_latitude', 'shop_longitude',
        )
        errors = []

        if email and User.objects.filter(email=email).exclude(pk=user.pk).exists():
            errors.append('Этот email уже занят другим аккаунтом')

        errors.extend(apply_avatar_update(user.profile, request.POST, request.FILES))
        errors.extend(apply_shop_update(user.profile, request.POST))

        if errors:
            return render(request, 'accounts/settings.html', {
                'form': form,
                'form_error': ' '.join(errors),
                'yandex_maps_api_key': yandex_maps_api_key(),
            })

        user.email = email
        user.first_name = first_name
        user.last_name = last_name
        user.save()

        user.profile.bio = bio
        user.profile.location = location[:100]
        user.profile.save()

        messages.success(request, 'Настройки сохранены!')
        return redirect('settings')

    return render(request, 'accounts/settings.html', {
        'form': _profile_form_defaults(user),
        'yandex_maps_api_key': yandex_maps_api_key(),
    })