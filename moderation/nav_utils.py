from .models import Report
from .moderator_utils import can_manage_moderators

try:
    from events.models import FestivalProposal
except ImportError:
    FestivalProposal = None

try:
    from messaging.support_utils import get_support_unread_for_staff
except ImportError:
    get_support_unread_for_staff = lambda: 0


def build_moderation_context(request, section='', **extra):
    ctx = {
        'mod_section': section,
        'mod_nav': {
            'reports_pending': Report.objects.filter(status=Report.STATUS_PENDING).count(),
            'proposals_pending': (
                FestivalProposal.objects.filter(status=FestivalProposal.STATUS_PENDING).count()
                if FestivalProposal else 0
            ),
            'support_unread': get_support_unread_for_staff(),
        },
        'can_manage_moderators': can_manage_moderators(request.user),
    }
    ctx.update(extra)
    return ctx
