from django.urls import path
from . import views

app_name = 'users'

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    path('profile/<str:username>/', views.profile, name='profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path("users/profile/edit/", views.edit_profile, name="edit_profile"),
    path('liked/', views.liked_videos, name='liked_videos'),
    path('subscriptions/', views.subscriptions, name='subscriptions'),
    path('profile/<str:username>/followers/', views.followers_list, name='followers_list'),
    path('profile/<str:username>/following/', views.following_list, name='following_list'),
    path('video/<int:video_id>/likes/', views.video_likes_list, name='video_likes_list'),
    path('profile/<str:username>/likes/', views.user_likes_list, name='user_likes_list'),
    path('toggle_subscription/<str:username>/', views.toggle_subscription, name='toggle_subscription'),
    path('profile/<str:username>/', views.profile, name='profile'),
    path("profile/<str:username>/followers/", views.followers_list, name="followers"),
    path("profile/<str:username>/following/", views.following_list, name="following"),
    path('chat/<str:username>/', views.chat_view, name='chat'),
    path('chat/<str:username>/send/', views.send_message, name='send_message'),
    path('chat/<str:username>/fetch/', views.fetch_messages, name='fetch_messages'),
    path('subscribe/<int:user_id>/status/', views.subscribe_status, name='subscribe_status'),
    path('subscribe/<int:user_id>/', views.subscribe_toggle, name='subscribe_toggle'),
    path('notifications/', views.notifications_page, name='notifications'),
    path('notifications/<int:notification_id>/read/', views.notification_api, name='notification_read'),
    path('notifications/mark-all-read/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    path('notifications/count/', views.get_notification_count, name='notification_count'),
    path('notifications.css', views.notifications_css, name='notifications_css'),
    path('notifications.js', views.notifications_js, name='notifications_js'),
    path('notifications/test/like/<int:user_id>/', views.create_like_notification_view, name='test_like_notification'),
    path('notifications/test/subscribe/<int:user_id>/', views.create_subscribe_notification_view,name='test_subscribe_notification'),
    path('message/<int:message_id>/delete/', views.delete_message, name='delete_message'),
    path('chat/<str:username>/mark-read/', views.mark_messages_as_read, name='mark_messages_read'),
]
