from django.apps import apps
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from .models import Report


def get_target_object(report_type, target_id):
    if report_type == Report.TYPE_POST:
        Post = apps.get_model('posts', 'Post')
        return Post.objects.filter(pk=target_id).select_related('author').first()
    if report_type == Report.TYPE_PRODUCT:
        Product = apps.get_model('shop', 'Product')
        return Product.objects.filter(pk=target_id).select_related('seller').first()
    if report_type == Report.TYPE_PROFILE:
        return User.objects.filter(pk=target_id).select_related('profile').first()
    return None


def get_target_owner(target, report_type):
    if not target:
        return None
    if report_type == Report.TYPE_POST:
        return target.author
    if report_type == Report.TYPE_PRODUCT:
        return target.seller
    if report_type == Report.TYPE_PROFILE:
        return target
    return None


def validate_report_submission(reporter, report_type, target_id, reason, details=''):
    if report_type not in dict(Report.REPORT_TYPES):
        return False, 'Некорректный тип жалобы'

    if reason not in dict(Report.REASON_CHOICES):
        return False, 'Выберите причину жалобы'

    details = (details or '').strip()
    if len(details) > 1000:
        return False, 'Комментарий слишком длинный'

    target = get_target_object(report_type, target_id)
    if not target:
        return False, 'Объект жалобы не найден'

    owner = get_target_owner(target, report_type)
    if owner and owner.id == reporter.id:
        return False, 'Нельзя пожаловаться на свой контент'

    if report_type == Report.TYPE_PROFILE and not target.is_active:
        return False, 'Профиль недоступен'

    if report_type == Report.TYPE_PRODUCT and not target.is_active:
        return False, 'Товар недоступен'

    if Report.objects.filter(
        reporter=reporter,
        report_type=report_type,
        target_id=target_id,
        status=Report.STATUS_PENDING,
    ).exists():
        return False, 'Вы уже отправили жалобу на этот объект'

    return True, ''


def build_target_summary(report):
    target = get_target_object(report.report_type, report.target_id)
    if not target:
        return {
            'exists': False,
            'title': 'Объект удалён',
            'subtitle': '',
            'url': '',
            'owner_username': '',
        }

    if report.report_type == Report.TYPE_POST:
        preview = (target.content or '').strip()[:120] or 'Пост без текста'
        return {
            'exists': True,
            'title': preview,
            'subtitle': f'Автор: {target.author.username}',
            'url': reverse('post_detail', args=[target.id]),
            'owner_username': target.author.username,
            'owner_id': target.author_id,
        }

    if report.report_type == Report.TYPE_PRODUCT:
        return {
            'exists': True,
            'title': target.title,
            'subtitle': f'Продавец: {target.seller.username}',
            'url': reverse('product_detail', args=[target.id]),
            'owner_username': target.seller.username,
            'owner_id': target.seller_id,
            'is_active': target.is_active,
        }

    if report.report_type == Report.TYPE_PROFILE:
        name = target.get_full_name() or target.username
        return {
            'exists': True,
            'title': name,
            'subtitle': f'@{target.username}',
            'url': reverse('profile', args=[target.username]),
            'owner_username': target.username,
            'owner_id': target.id,
            'is_active': target.is_active,
        }

    return {'exists': False, 'title': '', 'subtitle': '', 'url': ''}


def resolve_pending_reports(report_type, target_id, moderator, note='', status=Report.STATUS_RESOLVED):
    now = timezone.now()
    return Report.objects.filter(
        report_type=report_type,
        target_id=target_id,
        status=Report.STATUS_PENDING,
    ).update(
        status=status,
        moderator=moderator,
        moderator_note=note,
        resolved_at=now,
    )


def execute_moderation_action(report, action, moderator, note=''):
    note = (note or '').strip()[:500]
    target = get_target_object(report.report_type, report.target_id)

    if action == 'dismiss':
        report.status = Report.STATUS_DISMISSED
        report.moderator = moderator
        report.moderator_note = note
        report.resolved_at = timezone.now()
        report.save()
        return True, 'Жалоба отклонена'

    if action == 'delete_content':
        if not target:
            report.status = Report.STATUS_RESOLVED
            report.moderator = moderator
            report.moderator_note = note or 'Объект уже удалён'
            report.resolved_at = timezone.now()
            report.save()
            resolve_pending_reports(
                report.report_type,
                report.target_id,
                moderator,
                note or 'Объект уже удалён',
            )
            return True, 'Жалоба закрыта — объект уже удалён'

        if report.report_type == Report.TYPE_POST:
            target.delete()
            message = 'Пост удалён'
        elif report.report_type == Report.TYPE_PRODUCT:
            target.is_active = False
            target.save(update_fields=['is_active', 'updated_at'])
            message = 'Товар скрыт'
        elif report.report_type == Report.TYPE_PROFILE:
            target.is_active = False
            target.save(update_fields=['is_active'])
            message = 'Аккаунт заблокирован'
        else:
            return False, 'Неизвестный тип объекта'

        resolve_pending_reports(
            report.report_type,
            report.target_id,
            moderator,
            note or message,
        )
        report.refresh_from_db()
        return True, message

    if action == 'resolve':
        report.status = Report.STATUS_RESOLVED
        report.moderator = moderator
        report.moderator_note = note
        report.resolved_at = timezone.now()
        report.save()
        return True, 'Жалоба отмечена как решённая'

    return False, 'Неизвестное действие'
