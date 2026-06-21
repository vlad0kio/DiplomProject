from django.contrib import admin

from .models import (
    Conversation,
    GuestConversation,
    GuestMessage,
    Message,
    SupportConversation,
    SupportMessage,
)


@admin.register(GuestConversation)
class GuestConversationAdmin(admin.ModelAdmin):
    list_display = ('guest_name', 'recipient', 'updated_at')
    search_fields = ('guest_name', 'guest_email', 'recipient__username')
    raw_id_fields = ('recipient',)


@admin.register(GuestMessage)
class GuestMessageAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'sender_is_guest', 'text', 'created_at', 'is_read')
    list_filter = ('sender_is_guest', 'is_read')
    raw_id_fields = ('conversation', 'sender_user')


@admin.register(SupportConversation)
class SupportConversationAdmin(admin.ModelAdmin):
    list_display = ('client_display', 'user', 'guest_name', 'status', 'updated_at')
    list_filter = ('status',)
    search_fields = ('guest_name', 'guest_email', 'user__username')
    raw_id_fields = ('user', 'assigned_to')


@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'sender_type', 'text', 'created_at', 'is_read')
    list_filter = ('sender_type', 'is_read')
    raw_id_fields = ('conversation', 'sender_user')
