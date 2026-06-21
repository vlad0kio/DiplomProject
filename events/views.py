from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .festival_utils import festival_posts_queryset
from .models import Festival, FestivalProposal

FESTIVALS_PER_PAGE = 12


def festival_list(request):
    today = timezone.localdate()
    festivals_qs = Festival.objects.filter(is_published=True).select_related(
        'community_user', 'created_by',
    )
    festivals_qs = Festival.annotate_end_date(festivals_qs)
    upcoming = festivals_qs.filter(ends_on__gte=today).order_by('start_date')
    past = festivals_qs.filter(ends_on__lt=today).order_by('-start_date')[:6]

    paginator = Paginator(upcoming, FESTIVALS_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'page_obj': page_obj,
        'festivals': page_obj,
        'past_festivals': past,
        'proposals_count': FestivalProposal.objects.filter(
            status=FestivalProposal.STATUS_PENDING,
        ).count() if request.user.is_staff else None,
    }
    base_template = 'base_auth.html' if request.user.is_authenticated else 'base_guest.html'
    return render(request, 'events/festival_list.html', {**context, 'base_template': base_template})


def festival_detail(request, slug):
    from posts.views import prepare_feed_posts

    festival = get_object_or_404(
        Festival.objects.select_related('community_user', 'created_by'),
        slug=slug,
        is_published=True,
    )
    participation_posts = list(festival_posts_queryset(festival)[:24])
    prepare_feed_posts(participation_posts, request.user)

    base_template = 'base_auth.html' if request.user.is_authenticated else 'base_guest.html'
    return render(request, 'events/festival_detail.html', {
        'festival': festival,
        'participation_posts': participation_posts,
        'base_template': base_template,
    })


@login_required
def festival_propose(request):
    from .festival_utils import default_festival_form_data, parse_proposal_form

    form_data = default_festival_form_data()

    if request.method == 'POST':
        data, errors = parse_proposal_form(request.POST, request.FILES)
        form_data = {**default_festival_form_data(), **request.POST.dict(), **{
            'start_date': request.POST.get('start_date') or '',
            'end_date': request.POST.get('end_date') or '',
        }}

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            proposal = FestivalProposal(
                user=request.user,
                title=data['title'],
                hashtag=data['hashtag'],
                description=data['description'],
                event_type=data['event_type'],
                location=data['location'],
                proposed_start=data['proposed_start'],
                proposed_end=data['proposed_end'],
                organizer_type=data['organizer_type'],
                organizer_name=data['organizer_name'],
                community_name=data['community_name'],
                message=data['message'],
            )
            if data.get('cover_image'):
                proposal.cover_image = data['cover_image']
            proposal.save()
            messages.success(request, 'Спасибо! Ваше предложение отправлено администраторам.')
            return redirect('festival_list')

    return render(request, 'events/festival_propose.html', {
        'form_data': form_data,
        'form_mode': 'propose',
        'event_types': Festival.EVENT_TYPE_CHOICES,
        'organizer_types': Festival.ORGANIZER_CHOICES,
    })
