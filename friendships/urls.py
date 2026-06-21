from django.urls import path
from . import views

urlpatterns = [
    path('', views.friends_list, name='friends'),
    path('search/', views.search_friends, name='search_friends'),
    path('send/<int:user_id>/', views.send_friend_request, name='send_friend_request'),
    path('cancel/<int:user_id>/', views.cancel_friend_request, name='cancel_friend_request'),
    path('accept/<int:request_id>/', views.accept_friend_request, name='accept_friend_request'),
    path('reject/<int:request_id>/', views.reject_friend_request, name='reject_friend_request'),
    path('remove/<int:user_id>/', views.remove_friend, name='remove_friend'),
    path('follow/<int:user_id>/', views.follow_user, name='follow_user'),
    path('unfollow/<int:user_id>/', views.unfollow_user, name='unfollow_user'),
    path('following/', views.following_list, name='following_list'),
]