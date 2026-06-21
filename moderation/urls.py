from django.urls import path

from . import views

urlpatterns = [
    path('report/', views.submit_report, name='submit_report'),
    path('', views.moderation_dashboard, name='moderation_dashboard'),
    path('moderators/', views.moderation_moderators, name='moderation_moderators'),
    path('moderators/add/', views.moderation_add_moderator, name='moderation_add_moderator'),
    path('moderators/<int:user_id>/remove/', views.moderation_remove_moderator, name='moderation_remove_moderator'),
    path('reports/<int:report_id>/', views.moderation_report_detail, name='moderation_report_detail'),
    path('reports/<int:report_id>/action/', views.moderation_report_action, name='moderation_report_action'),
    path('festivals/', views.moderation_festivals, name='moderation_festivals'),
    path('festivals/create/', views.moderation_festival_create, name='moderation_festival_create'),
    path('festivals/<int:festival_id>/edit/', views.moderation_festival_edit, name='moderation_festival_edit'),
    path('festivals/<int:festival_id>/delete/', views.moderation_festival_delete, name='moderation_festival_delete'),
    path('festivals/proposals/', views.moderation_festival_proposals, name='moderation_festival_proposals'),
    path('festivals/proposals/<int:proposal_id>/review/', views.moderation_festival_proposal_review, name='moderation_festival_proposal_review'),
]
