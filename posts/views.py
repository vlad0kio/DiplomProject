from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.template.loader import render_to_string

from friendships.follow_utils import get_following_feed_state, get_following_user_ids
from .models import Post, PostImage, Like, Comment
from .media_utils import MAX_MEDIA_PER_POST, validate_media_file
from .comment_utils import (
    attach_comment_threads,
    attach_recent_comments,
    notify_for_comment,
    serialize_comment,
    validate_comment_text,
)

POSTS_PER_PAGE = 10


def prepare_feed_posts(posts, user):
    for post in posts:
        post.likes_count = Like.objects.filter(post=post).count()
        post.comments_count = Comment.objects.filter(post=post).count()

        if user and user.is_authenticated:
            post.is_liked = Like.objects.filter(post=post, user=user).exists()
        else:
            post.is_liked = False

    attach_comment_threads(posts)
    attach_recent_comments(posts, limit=3)


def _feed_scope(request):
    scope = (request.GET.get('scope') or 'all').strip().lower()
    return 'following' if scope == 'following' else 'all'


def feed(request):
    """
    Лента постов - доступна всем пользователям
    Для неавторизованных показываем посты без возможности взаимодействия
    scope=following — только посты от авторов в подписках (без своих)
    """
    scope = _feed_scope(request)
    posts_list = Post.objects.filter(is_public=True).prefetch_related('images')
    following_feed_state = None

    if scope == 'following':
        if not request.user.is_authenticated:
            scope = 'all'
        else:
            following_feed_state = get_following_feed_state(request.user, 'post')
            following_ids = get_following_user_ids(request.user)
            if following_ids:
                posts_list = posts_list.filter(author_id__in=following_ids)
            else:
                posts_list = posts_list.none()

    posts_list = posts_list.order_by('-created_at')

    paginator = Paginator(posts_list, POSTS_PER_PAGE)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    prepare_feed_posts(page_obj, request.user)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        html = render_to_string(
            'posts/partials/feed_posts_list.html',
            {'posts': page_obj, 'user': request.user},
            request=request,
        )
        return JsonResponse({
            'success': True,
            'html': html,
            'has_next': page_obj.has_next(),
            'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
        })

    context = {
        'posts': page_obj,
        'page_obj': page_obj,
        'has_next': page_obj.has_next(),
        'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
        'user_authenticated': request.user.is_authenticated,
        'feed_scope': scope,
        'following_feed_state': following_feed_state,
    }

    return render(request, 'posts/feed.html', context)


def post_detail(request, post_id):
    """Страница одного поста — по ссылке «Поделиться»."""
    post = get_object_or_404(Post.objects.prefetch_related('images'), pk=post_id)

    if not post.is_public:
        if not request.user.is_authenticated or request.user != post.author:
            raise Http404

    prepare_feed_posts([post], request.user)
    attach_comment_threads([post])

    return render(request, 'posts/post_detail.html', {'post': post})


@login_required
def create_post(request):
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        media_files = request.FILES.getlist('media')
        if not media_files:
            media_files = request.FILES.getlist('images')
        if not media_files:
            legacy = request.FILES.get('image')
            if legacy:
                media_files = [legacy]

        if not content and not media_files:
            messages.error(request, 'Добавьте текст, фото или видео')
            return redirect('feed')

        if len(media_files) > MAX_MEDIA_PER_POST:
            messages.error(request, f'Можно прикрепить не больше {MAX_MEDIA_PER_POST} файлов')
            return redirect('feed')

        post = Post.objects.create(author=request.user, content=content)
        order = 0
        for media_file in media_files:
            ok, result = validate_media_file(media_file)
            if not ok:
                messages.error(request, result)
                continue

            if result == PostImage.TYPE_VIDEO:
                PostImage.objects.create(
                    post=post,
                    video=media_file,
                    media_type=PostImage.TYPE_VIDEO,
                    order=order,
                )
            else:
                PostImage.objects.create(
                    post=post,
                    image=media_file,
                    media_type=PostImage.TYPE_IMAGE,
                    order=order,
                )
            order += 1

    return redirect('feed')


@login_required
@require_POST
def like_post(request, post_id):
    try:
        post = Post.objects.get(id=post_id)
        like, created = Like.objects.get_or_create(post=post, user=request.user)

        if not created:
            like.delete()

        likes_count = Like.objects.filter(post=post).count()

        return JsonResponse({
            'success': True,
            'likes_count': likes_count,
            'is_liked': created
        })

    except Post.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Пост не найден'
        }, status=404)


@login_required
@require_POST
def add_comment(request, post_id):
    try:
        post = Post.objects.get(id=post_id)
        text, error = validate_comment_text(request.POST.get('text', ''))
        if error:
            return JsonResponse({'success': False, 'error': error})

        if not post.allow_comments:
            return JsonResponse({'success': False, 'error': 'Комментарии отключены'})

        parent = None
        parent_id = request.POST.get('parent_id', '').strip()
        if parent_id:
            try:
                parent = Comment.objects.get(pk=int(parent_id), post=post)
            except (Comment.DoesNotExist, ValueError):
                return JsonResponse({'success': False, 'error': 'Комментарий для ответа не найден'})

        comment = Comment.objects.create(
            post=post,
            author=request.user,
            text=text,
            parent=parent,
        )
        notify_for_comment(comment)

        comment = Comment.objects.select_related(
            'author', 'author__profile', 'parent__author',
        ).get(pk=comment.pk)
        payload = serialize_comment(comment)
        payload['success'] = True
        return JsonResponse(payload)
    except Post.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Пост не найден'
        }, status=404)
