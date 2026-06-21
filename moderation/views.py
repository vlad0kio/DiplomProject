import json

from django.contrib import messages
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import staff_required, superuser_required
from .models import Report
from .moderator_utils import add_moderator, get_moderators, remove_moderator
from .nav_utils import build_moderation_context
from .report_utils import (
    build_target_summary,
    execute_moderation_action,
    validate_report_submission,
)

try:
    from events.models import Festival, FestivalProposal
    from events.festival_utils import create_festival_from_proposal, normalize_hashtag, parse_festival_form, default_festival_form_data
except ImportError:
    Festival = None
    FestivalProposal = None
    create_festival_from_proposal = None
    normalize_hashtag = None
    parse_festival_form = None
    default_festival_form_data = None


def _mod_render(request, template, section, context=None):
    context = context or {}
    return render(request, template, {
        **build_moderation_context(request, section),
        **context,
    })


@require_POST
def submit_report(request):
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'Требуется авторизация'}, status=401)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = request.POST

    report_type = (payload.get('report_type') or '').strip()
    target_id = payload.get('target_id')
    reason = (payload.get('reason') or '').strip()
    details = (payload.get('details') or '').strip()

    try:
        target_id = int(target_id)
    except (TypeError, ValueError):
        return JsonResponse({'success': False, 'error': 'Некорректный объект жалобы'})

    ok, error = validate_report_submission(
        request.user,
        report_type,
        target_id,
        reason,
        details,
    )
    if not ok:
        return JsonResponse({'success': False, 'error': error})

    Report.objects.create(
        reporter=request.user,
        report_type=report_type,
        target_id=target_id,
        reason=reason,
        details=details,
    )
    return JsonResponse({'success': True, 'message': 'Жалоба отправлена модераторам'})


@staff_required
def moderation_dashboard(request):
    status_filter = request.GET.get('status', Report.STATUS_PENDING)
    if status_filter not in dict(Report.STATUS_CHOICES):
        status_filter = Report.STATUS_PENDING

    reports_qs = Report.objects.select_related('reporter', 'moderator')
    if status_filter != 'all':
        reports_qs = reports_qs.filter(status=status_filter)

    reports = list(reports_qs[:100])
    for report in reports:
        report.target_summary = build_target_summary(report)

    stats = {
        'pending': Report.objects.filter(status=Report.STATUS_PENDING).count(),
        'resolved': Report.objects.filter(status=Report.STATUS_RESOLVED).count(),
        'dismissed': Report.objects.filter(status=Report.STATUS_DISMISSED).count(),
    }

    type_stats = (
        Report.objects.filter(status=Report.STATUS_PENDING)
        .values('report_type')
        .annotate(count=Count('id'))
    )
    pending_by_type = {row['report_type']: row['count'] for row in type_stats}

    return _mod_render(request, 'moderation/dashboard.html', 'reports', {
        'reports': reports,
        'status_filter': status_filter,
        'stats': stats,
        'pending_by_type': pending_by_type,
        'report_types': Report.REPORT_TYPES,
        'status_choices': Report.STATUS_CHOICES,
        'reason_choices': Report.REASON_CHOICES,
    })


@staff_required
def moderation_report_detail(request, report_id):
    report = get_object_or_404(
        Report.objects.select_related('reporter', 'moderator'),
        pk=report_id,
    )
    target_summary = build_target_summary(report)

    related_reports = Report.objects.filter(
        report_type=report.report_type,
        target_id=report.target_id,
    ).select_related('reporter', 'moderator').order_by('-created_at')[:20]

    return _mod_render(request, 'moderation/report_detail.html', 'reports', {
        'report': report,
        'target_summary': target_summary,
        'related_reports': related_reports,
        'reason_choices': Report.REASON_CHOICES,
    })


@staff_required
@require_POST
def moderation_report_action(request, report_id):
    report = get_object_or_404(Report, pk=report_id)
    action = (request.POST.get('action') or '').strip()
    note = (request.POST.get('note') or '').strip()

    ok, message = execute_moderation_action(report, action, request.user, note)
    if ok:
        messages.success(request, message)
    else:
        messages.error(request, message)

    next_url = request.POST.get('next') or 'moderation_dashboard'
    return redirect(next_url)


@superuser_required
def moderation_moderators(request):
    moderators = get_moderators()
    return _mod_render(request, 'moderation/moderators.html', 'moderators', {
        'moderators': moderators,
    })


@superuser_required
@require_POST
def moderation_add_moderator(request):
    username = request.POST.get('username', '')
    ok, message = add_moderator(request.user, username)
    if ok:
        messages.success(request, message)
    else:
        messages.error(request, message)
    return redirect('moderation_moderators')


@superuser_required
@require_POST
def moderation_remove_moderator(request, user_id):
    ok, message = remove_moderator(request.user, user_id)
    if ok:
        messages.success(request, message)
    else:
        messages.error(request, message)
    return redirect('moderation_moderators')


@staff_required
def moderation_festival_proposals(request):
    if FestivalProposal is None:
        messages.error(request, 'Модуль мероприятий не подключён')
        return redirect('moderation_dashboard')

    status_filter = request.GET.get('status', FestivalProposal.STATUS_PENDING)
    proposals_qs = FestivalProposal.objects.select_related('user', 'reviewed_by')
    if status_filter != 'all':
        proposals_qs = proposals_qs.filter(status=status_filter)

    proposals = list(proposals_qs[:100])
    stats = {
        'pending': FestivalProposal.objects.filter(status=FestivalProposal.STATUS_PENDING).count(),
        'approved': FestivalProposal.objects.filter(status=FestivalProposal.STATUS_APPROVED).count(),
        'rejected': FestivalProposal.objects.filter(status=FestivalProposal.STATUS_REJECTED).count(),
    }

    return _mod_render(request, 'moderation/festival_proposals.html', 'proposals', {
        'proposals': proposals,
        'status_filter': status_filter,
        'stats': stats,
    })


@staff_required
def moderation_festivals(request):
    if Festival is None:
        messages.error(request, 'Модуль мероприятий не подключён')
        return redirect('moderation_dashboard')

    festivals = list(
        Festival.objects.select_related('community_user', 'created_by').order_by('-start_date')[:200]
    )
    return _mod_render(request, 'moderation/festivals.html', 'festivals', {
        'festivals': festivals,
    })


@staff_required
def moderation_festival_create(request):
    if Festival is None or parse_festival_form is None:
        messages.error(request, 'Модуль мероприятий не подключён')
        return redirect('moderation_dashboard')

    form_data = default_festival_form_data() if default_festival_form_data else {}
    if request.method == 'POST':
        data, errors = parse_festival_form(request.POST, request.FILES)
        form_data = request.POST
        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            festival = Festival(created_by=request.user, **{
                k: v for k, v in data.items() if k != 'cover_image'
            })
            if data.get('cover_image'):
                festival.cover_image = data['cover_image']
            festival.save()
            messages.success(request, f'Фестиваль «{festival.title}» создан')
            return redirect('moderation_festivals')

    return _mod_render(request, 'moderation/festival_form.html', 'festival_create', {
        'form_data': form_data,
        'form_mode': 'admin',
        'is_edit': False,
        'festival': None,
        'event_types': Festival.EVENT_TYPE_CHOICES,
        'organizer_types': Festival.ORGANIZER_CHOICES,
    })


@staff_required
def moderation_festival_edit(request, festival_id):
    if Festival is None or parse_festival_form is None:
        messages.error(request, 'Модуль мероприятий не подключён')
        return redirect('moderation_dashboard')

    festival = get_object_or_404(Festival, pk=festival_id)
    form_data = None

    if request.method == 'POST':
        data, errors = parse_festival_form(request.POST, request.FILES)
        form_data = request.POST
        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            for key, value in data.items():
                if key == 'cover_image':
                    if value:
                        festival.cover_image = value
                else:
                    setattr(festival, key, value)
            festival.save()
            messages.success(request, 'Фестиваль обновлён')
            return redirect('moderation_festivals')

    if form_data is None:
        form_data = {
            'title': festival.title,
            'hashtag': festival.hashtag,
            'description': festival.description,
            'event_type': festival.event_type,
            'location': festival.location,
            'organizer_type': festival.organizer_type,
            'organizer_name': festival.organizer_name,
            'start_date': festival.start_date.isoformat() if festival.start_date else '',
            'end_date': festival.end_date.isoformat() if festival.end_date else '',
            'is_published': 'on' if festival.is_published else '',
            'community_user_id': festival.community_user_id or '',
        }

    return _mod_render(request, 'moderation/festival_form.html', 'festivals', {
        'form_data': form_data,
        'form_mode': 'admin',
        'is_edit': True,
        'festival': festival,
        'event_types': Festival.EVENT_TYPE_CHOICES,
        'organizer_types': Festival.ORGANIZER_CHOICES,
    })


@staff_required
@require_POST
def moderation_festival_delete(request, festival_id):
    festival = get_object_or_404(Festival, pk=festival_id)
    title = festival.title
    festival.delete()
    messages.success(request, f'Фестиваль «{title}» удалён')
    return redirect('moderation_festivals')


@staff_required
@require_POST
def moderation_festival_proposal_review(request, proposal_id):
    if FestivalProposal is None:
        messages.error(request, 'Модуль мероприятий не подключён')
        return redirect('moderation_dashboard')

    proposal = get_object_or_404(FestivalProposal, pk=proposal_id)
    action = request.POST.get('action', '')
    admin_note = (request.POST.get('admin_note') or '').strip()

    if action == 'approve':
        if create_festival_from_proposal is None:
            messages.error(request, 'Модуль мероприятий не подключён')
            return redirect('moderation_festival_proposals')

        hashtag = proposal.hashtag or normalize_hashtag('', proposal.title)
        if Festival.objects.filter(hashtag=hashtag).exists():
            messages.error(
                request,
                f'Нельзя одобрить: фестиваль с хештегом #{hashtag} уже существует. '
                'Измените хештег вручную или отклоните заявку.',
            )
            return redirect('moderation_festival_proposals')

        festival = create_festival_from_proposal(proposal, request.user)
        proposal.status = FestivalProposal.STATUS_APPROVED
        proposal.admin_note = admin_note
        proposal.reviewed_by = request.user
        proposal.save()
        messages.success(
            request,
            f'Предложение одобрено. Фестиваль «{festival.title}» опубликован.',
        )
    elif action == 'reject':
        proposal.status = FestivalProposal.STATUS_REJECTED
        proposal.admin_note = admin_note
        proposal.reviewed_by = request.user
        proposal.save()
        messages.info(request, 'Предложение отклонено')
    else:
        messages.error(request, 'Неизвестное действие')

    return redirect('moderation_festival_proposals')
