from django.urls import path
from . import views
from . import guest_views
from . import support_views

urlpatterns = [
    path('', views.messages_page, name='messages'),
    path('unread-count/', views.unread_counts, name='messages_unread_count'),
    path('guest/identity/', guest_views.guest_identity, name='guest_identity'),
    path('guest/start/<int:user_id>/', guest_views.guest_start_conversation, name='guest_start_conversation'),
    path('guest/c/<uuid:access_key>/', guest_views.guest_conversation, name='guest_conversation'),
    path('guest/c/<uuid:access_key>/send/', guest_views.guest_send_message, name='guest_send_message'),
    path('guest/c/<uuid:access_key>/sync/<int:last_message_id>/', guest_views.guest_client_sync, name='guest_client_sync'),
    path('guest/chat/<int:conversation_id>/', guest_views.guest_conversation_reply, name='guest_conversation_reply'),
    path('guest/chat/<int:conversation_id>/send/', guest_views.guest_reply_send, name='guest_reply_send'),
    path('guest/sync/<int:conversation_id>/<int:last_message_id>/', guest_views.guest_sync_chat, name='guest_sync_chat'),
    path('support/', support_views.support_chat, name='support_chat'),
    path('support/send/', support_views.support_send, name='support_send'),
    path('support/sync/<int:conversation_id>/<int:last_message_id>/', support_views.support_sync, name='support_sync'),
    path('support/staff/', support_views.support_staff_list, name='support_staff_list'),
    path('support/staff/<int:conversation_id>/', support_views.support_staff_chat, name='support_staff_chat'),
    path('support/staff/<int:conversation_id>/send/', support_views.support_staff_send, name='support_staff_send'),
    path('support/staff/<int:conversation_id>/close/', support_views.support_staff_close, name='support_staff_close'),
    path('<int:user_id>/', views.conversation, name='conversation'),
    path('send/<int:user_id>/', views.send_message, name='send_message'),
    path('share/recipients/', views.share_recipients, name='share_recipients'),
    path('share/', views.share_in_message, name='share_in_message'),
    path('edit/<int:message_id>/', views.edit_message, name='edit_message'),
    path('delete/<int:message_id>/', views.delete_message, name='delete_message'),
    path('sync/<int:conversation_id>/<int:last_message_id>/', views.sync_chat, name='sync_chat'),
    path('new/<int:conversation_id>/<int:last_message_id>/', views.get_new_messages, name='get_new_messages'),
    path('start/<int:user_id>/', views.start_conversation, name='start_conversation'),
]
