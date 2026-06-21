from django.contrib import admin

from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'report_type',
        'target_id',
        'reporter',
        'reason',
        'status',
        'created_at',
    )
    list_filter = ('status', 'report_type', 'reason')
    search_fields = ('reporter__username', 'details', 'moderator_note')
    readonly_fields = ('created_at', 'resolved_at')
