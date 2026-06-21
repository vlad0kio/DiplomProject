from django.contrib import admin

from .models import Festival, FestivalProposal


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'hashtag', 'start_date', 'is_published', 'created_at')
    list_filter = ('is_published', 'event_type', 'organizer_type', 'start_date')
    search_fields = ('title', 'location', 'description', 'organizer_name', 'hashtag')
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'start_date'
    raw_id_fields = ('community_user', 'created_by')


@admin.register(FestivalProposal)
class FestivalProposalAdmin(admin.ModelAdmin):
    list_display = ('title', 'submitter_display', 'status', 'proposed_start', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'guest_name', 'guest_email', 'community_name', 'message')
    readonly_fields = ('created_at',)
    raw_id_fields = ('user', 'reviewed_by')
