from django.urls import path

from . import views

urlpatterns = [
    path('', views.product_feed, name='product_feed'),
    path('new/', views.product_create, name='product_create'),
    path('<int:product_id>/', views.product_detail, name='product_detail'),
    path('<int:product_id>/edit/', views.product_edit, name='product_edit'),
    path('<int:product_id>/delete/', views.product_delete, name='product_delete'),
    path('<int:product_id>/review/', views.add_review, name='product_add_review'),
]
