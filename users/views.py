import json
import logging  # Добавил для extra дебага, круто для адекватности

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib import messages
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from django.views.decorators.http import require_POST, require_GET
from .models import Notification
from videos.models import Video, Short, Like
from users.models import Profile, Message, Subscription
from users.forms import ProfileForm
from django.urls import reverse
from django.db.models import Prefetch  # Добавил для оптимизации queries, круто!

logger = logging.getLogger(__name__)

@login_required
@require_GET
def fetch_messages(request, username):
    if not request.user.is_authenticated:  # Extra проверка, чтоб адекватно
        logger.warning('Unauthorized access to fetch_messages')
        return JsonResponse({'error': 'Not authenticated'}, status=403)
    chat_user = get_object_or_404(User, username=username)
    messages_qs = Message.objects.filter(
        sender__in=[request.user, chat_user],
        recipient__in=[request.user, chat_user]
    ).order_by('timestamp').select_related('sender', 'sender__profile')  # Оптимизация: select_related для avatar/verified
    messages_list = [
        {
            'sender': m.sender.username,
            'content': m.content,
            'timestamp': m.timestamp.strftime('%H:%M'),
            'avatar': m.sender.profile.avatar.url if m.sender.profile.avatar else '/static/chat/default_avatar.png',
            'is_verified': m.sender.profile.is_verified
        } for m in messages_qs
    ]
    return JsonResponse({'messages': messages_list})

@login_required
def chat_view(request, username):
    if not request.user.is_authenticated:  # Extra, адекватно redirect
        logger.warning('Unauthorized access to chat_view')
        return redirect('users:login')
    chat_user = get_object_or_404(User, username=username)

    if request.method == "POST":
        try:
            data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
            content = data.get('content')
            if content:
                message = Message.objects.create(sender=request.user, recipient=chat_user, content=content)
                logger.info(f'Message created from {request.user.username} to {chat_user.username}')
                return JsonResponse({
                    'success': True,
                    'message': {
                        'sender': request.user.username,
                        'content': content,
                        'timestamp': message.timestamp.strftime('%H:%M'),
                        'avatar': request.user.profile.avatar.url if request.user.profile.avatar else '/static/chat/default_avatar.png',
                        'is_verified': request.user.profile.is_verified
                    }
                })
            return HttpResponseBadRequest('No content')
        except json.JSONDecodeError:
            logger.error('Invalid JSON in chat_view POST')
            return HttpResponseBadRequest('Invalid JSON')
        except Exception as e:
            logger.error(f'Error in chat_view POST: {str(e)}')
            return HttpResponseBadRequest('Server error')

    messages_qs = Message.objects.filter(
        sender__in=[request.user, chat_user],
        recipient__in=[request.user, chat_user]
    ).order_by('timestamp').select_related('sender', 'recipient')  # Оптимизация
    return render(request, 'chat/chat.html', {
        'chat_user': chat_user,
        'messages': messages_qs,
    })

@login_required
def toggle_subscription(request, channel_id):  # Фикс: channel_id как int, матчит urls.py
    channel = get_object_or_404(User, id=channel_id)
    subscriber = request.user

    if channel == subscriber:
        return redirect("users:profile", username=channel.username)  # Добавил users:

    subscription, created = Subscription.objects.get_or_create(
        subscriber=subscriber, channel=channel
    )

    if not created:  # уже подписан → отписываем
        subscription.delete()

    return redirect("users:profile", username=channel.username)  # Добавил users:

@login_required
@require_GET
def subscribe_status(request, channel_id):  # Фикс: channel_id как int
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=403)
    target_user = get_object_or_404(User, id=channel_id)
    subscribed = Subscription.objects.filter(subscriber=request.user, channel=target_user).exists()
    return JsonResponse({'subscribed': subscribed})

@login_required
@require_POST
def subscribe_toggle(request, channel_id):  # Фикс: channel_id, убрал дубль с username версией
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=403)
    target_user = get_object_or_404(User, id=channel_id)
    try:
        data = json.loads(request.body)
        subscribe = data.get('subscribe', True)
        if subscribe:
            Subscription.objects.get_or_create(subscriber=request.user, channel=target_user)
        else:
            Subscription.objects.filter(subscriber=request.user, channel=target_user).delete()
        return JsonResponse({'subscribed': subscribe})
    except json.JSONDecodeError:
        return HttpResponseBadRequest('Invalid JSON')

@login_required
def edit_profile(request):
    try:
        profile = Profile.objects.get(user=request.user)
    except Profile.DoesNotExist:
        # Если профиля нет - создаем
        profile = Profile.objects.create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('users:profile', username=request.user.username)
    else:
        form = ProfileForm(instance=profile)

    return render(request, 'users/edit_profile.html', {'form': form, 'profile': profile})

@login_required
def followers_list(request, username):
    """Страница подписчиков пользователя"""
    user = get_object_or_404(User, username=username)

    # Альтернативный способ: через модель Subscription, с select_related для перфа
    subscriptions = Subscription.objects.filter(channel=user).select_related('subscriber')
    followers = [sub.subscriber for sub in subscriptions]

    return render(request, 'users/followers_list.html', {
        'profile_user': user,
        'followers': followers,
        'followers_count': len(followers)
    })

@login_required
def following_list(request, username):
    """Страница подписок пользователя"""
    user = get_object_or_404(User, username=username)

    # С select_related
    subscriptions = Subscription.objects.filter(subscriber=user).select_related('channel')
    following = [sub.channel for sub in subscriptions]

    return render(request, 'users/following_list.html', {
        'profile_user': user,
        'following': following,
        'following_count': len(following)
    })

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно!')
            return redirect('videos:home')  # ИЗМЕНИЛИ здесь
        else:
            messages.error(request, 'Ошибка регистрации.')
    else:
        form = UserCreationForm()
    return render(request, 'users/register.html', {'form': form})

def login_user(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Добро пожаловать, {username}!')
                return redirect('videos:home')  # ИЗМЕНИЛИ здесь
    else:
        form = AuthenticationForm()
    return render(request, 'users/login.html', {'form': form})

def logout_user(request):
    logout(request)
    messages.info(request, 'Вы вышли из системы.')
    return redirect('videos:home')

def profile(request, username):
    user = get_object_or_404(User, username=username)
    profile = get_object_or_404(Profile, user=user)

    # Видео пользователя с prefetch
    videos = Video.objects.filter(author=user).prefetch_related('author__profile')

    # Шорты пользователя
    shorts = Short.objects.filter(author=user).prefetch_related('author__profile')

    # Проверяем, подписан ли текущий пользователь
    is_subscribed = False
    if request.user.is_authenticated and request.user != user:
        is_subscribed = Subscription.objects.filter(
            subscriber=request.user,
            channel=user
        ).exists()

    # ПРАВИЛЬНАЯ СТАТИСТИКА:
    total_views = sum(video.views for video in videos) + sum(short.views for short in shorts)
    total_videos = videos.count()
    total_shorts = shorts.count()

    # ✅ ИСПРАВЛЕННЫЕ СТРОКИ:
    subscribers_count = Subscription.objects.filter(channel=user).count()  # подписчики канала, count для перфа
    user_subscriptions = Subscription.objects.filter(subscriber=user).count()  # подписки пользователя

    # Считаем ВСЕ лайки
    total_likes = sum(video.likes_count for video in videos) + sum(short.likes_count for short in shorts)

    return render(request, 'users/profile.html', {
        'profile_user': user,
        'profile': profile,
        'videos': videos,
        'shorts': shorts,
        'is_subscribed': is_subscribed,
        'total_views': total_views,
        'total_videos': total_videos,
        'total_shorts': total_shorts,
        'subscribers_count': subscribers_count,
        'user_subscriptions': user_subscriptions,
        'total_likes': total_likes,
    })

@login_required
def liked_videos(request):
    # Видео, которые пользователь лайкнул + оптимизация запросов
    user_likes = Like.objects.filter(
        user=request.user,
        like_status=True
    ).select_related('video', 'video__author', 'video__author__profile')

    liked_videos = [like.video for like in user_likes]

    return render(request, 'users/liked_videos.html', {
        'liked_videos': liked_videos
    })

@login_required
def subscriptions(request):
    # Каналы, на которые подписан пользователь с select
    user_subs = Subscription.objects.filter(subscriber=request.user).select_related('channel')
    channels = [sub.channel for sub in user_subs]

    # Видео от подписок с order
    sub_videos = Video.objects.filter(author__in=channels).order_by('-created_at')

    return render(request, 'users/subscriptions.html', {
        'channels': channels,
        'sub_videos': sub_videos
    })

@login_required
def video_likes_list(request, video_id):
    """Страница кто лайкнул видео"""
    video = get_object_or_404(Video, id=video_id)
    likes = Like.objects.filter(video=video, like_status=True)
    users_who_liked = [like.user for like in likes]

    return render(request, 'users/video_likes_list.html', {
        'video': video,
        'users_who_liked': users_who_liked,
        'likes_count': likes.count()
    })

@login_required
def user_likes_list(request, username):
    """Страница всех лайков пользователя (кто лайкнул его видео)"""
    user = get_object_or_404(User, username=username)

    # Все лайки на видео этого пользователя
    video_likes = Like.objects.filter(video__author=user, like_status=True)

    # Группируем по пользователям
    user_likes_count = {}
    for like in video_likes:
        if like.user in user_likes_count:
            user_likes_count[like.user] += 1
        else:
            user_likes_count[like.user] = 1

    # Сортируем по количеству лайков
    sorted_users = sorted(user_likes_count.items(), key=lambda x: x[1], reverse=True)

    return render(request, 'users/user_likes_list.html', {
        'profile_user': user,
        'user_likes': sorted_users,
        'total_likes_count': video_likes.count(),
        'unique_likers_count': len(user_likes_count)
    })

@login_required
@require_POST
def notification_api(request, notification_id):
    """API для работы с уведомлениями"""
    try:
        notification = get_object_or_404(Notification, id=notification_id, recipient=request.user)

        # Пометить как прочитанное
        notification.mark_as_read()
        return JsonResponse({'status': 'success', 'message': 'Уведомление прочитано'})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)})

    return JsonResponse({'status': 'error', 'message': 'Неверный запрос'})

@login_required
@require_POST
def mark_all_notifications_read(request):
    """Пометить все уведомления как прочитанные"""
    try:
        unread_count = Notification.get_unread_count(request.user)
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)

        return JsonResponse({
            'status': 'success',
            'message': f'Все уведомления ({unread_count}) помечены как прочитанные'
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)})

    return JsonResponse({'status': 'error', 'message': 'Неверный запрос'})

@login_required
def get_notification_count(request):
    """Получить количество непрочитанных уведомлений для AJAX"""
    try:
        count = Notification.get_unread_count(request.user)
        return JsonResponse({'count': count})
    except:
        return JsonResponse({'count': 0})

def create_sample_notifications(user):
    """Создать тестовые уведомления для пользователя"""
    try:
        # Уведомление о подписке
        Notification.objects.create(
            recipient=user,
            sender=user,
            notification_type='subscribe',
            message='подписался(ась) на вас',
            target_url=reverse('users:profile', kwargs={'username': user.username})
        )

        # Уведомление о лайке
        Notification.objects.create(
            recipient=user,
            sender=user,
            notification_type='like',
            message='оценил(а) ваше видео',
            target_url=reverse('videos:home')
        )

        # Уведомление о сообщении
        Notification.objects.create(
            recipient=user,
            sender=user,
            notification_type='message',
            message='отправил(а) вам сообщение',
            target_url=reverse('users:chat', kwargs={'username': user.username})
        )

        print("Sample notifications created successfully")
    except Exception as e:
        print(f"Error creating sample notifications: {e}")

@login_required
def notifications_page(request):
    """Страница со всеми уведомлениями"""
    try:
        # Получаем сгруппированные уведомления
        grouped_notifications = Notification.get_grouped_notifications(request.user)

        # Преобразуем в нужный формат для шаблона
        notifications = [item['notification'] for item in grouped_notifications]

        # Получаем количество непрочитанных ДО пометки как прочитанных
        unread_count = Notification.get_unread_count(request.user)

        # Помечаем уведомления как прочитанные при открытии страницы (по твоему второму варианту)
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)

        # Создаём тестовые уведомления если их нет
        if len(notifications) == 0:
            create_sample_notifications(request.user)
            grouped_notifications = Notification.get_grouped_notifications(request.user)
            notifications = [item['notification'] for item in grouped_notifications]

        context = {
            'notifications': notifications,
            'grouped_notifications': grouped_notifications,  # ✅ ДЛЯ ГРУППИРОВКИ
            'unread_count': unread_count,
        }
        return render(request, 'users/notifications.html', context)

    except Exception as e:
        print(f"Error in notifications_page: {e}")
        context = {
            'notifications': [],
            'grouped_notifications': [],
            'unread_count': 0,
        }
        return render(request, 'users/notifications.html', context)

def notifications_css(request):
    """Отдаём CSS как статику"""
    return HttpResponse(open('users/templates/users/messages/css/notifications.css').read(), content_type='text/css')

def notifications_js(request):
    """Отдаём JS как статику"""
    return HttpResponse(open('users/templates/users/messages/js/notifications.js').read(), content_type='application/javascript')

@login_required
@require_POST
def send_message(request, username):
    """Отправка сообщения - API endpoint"""
    if request.method == 'POST':
        try:
            recipient = get_object_or_404(User, username=username)
            content = request.POST.get('content', '').strip()
            file = request.FILES.get('file')

            if not content and not file:
                return JsonResponse({
                    'status': 'error',
                    'message': 'Сообщение не может быть пустым'
                }, status=400)

            # Создаем сообщение (по умолчанию is_read=False)
            message = Message.objects.create(
                sender=request.user,
                recipient=recipient,
                content=content,
                file=file
                # is_read=False по умолчанию
            )


            notification = Notification.create_message_notification(
                recipient=recipient,
                sender=request.user,
                message_content=content,
                file_name=file.name if file else None
            )

            response_data = {
                'status': 'success',
                'message': {
                    'id': message.id,
                    'content': message.content,
                    'file_url': message.file.url if message.file else None,
                    'sender': request.user.id,
                    'sender_username': request.user.username,
                    'sender_avatar': request.user.profile.avatar.url if hasattr(request.user,
                                                                                'profile') and request.user.profile.avatar else None,
                    'sender_verified': request.user.profile.is_verified if hasattr(request.user, 'profile') else False,
                    'timestamp': message.timestamp.strftime('%H:%M'),
                }
            }

            return JsonResponse(response_data)

        except Exception as e:
            print(f"Ошибка отправки сообщения: {e}")
            return JsonResponse({
                'status': 'error',
                'message': f'Ошибка отправки: {str(e)}'
            }, status=500)

    return JsonResponse({'status': 'error', 'message': 'Неверный метод'}, status=405)

def notification_context(request):
    """Контекстный процессор для уведомлений (для base.html)"""
    if not hasattr(request, 'user') or not request.user.is_authenticated:
        return {
            'unread_notifications_count': 0,
            'recent_notifications': []
        }

    try:
        unread_count = Notification.get_unread_count(request.user)
        recent_notifications = Notification.get_recent_notifications(request.user, 5)

        return {
            'unread_notifications_count': unread_count,
            'recent_notifications': recent_notifications
        }
    except:
        return {
            'unread_notifications_count': 0,
            'recent_notifications': []
        }

@login_required
@require_POST
def create_like_notification_view(request, user_id):
    """Тестовая функция для создания уведомления о лайке"""
    try:
        target_user = get_object_or_404(User, id=user_id)

        # Создаем тестовое уведомление о лайке
        notification = Notification.objects.create(
            recipient=target_user,
            sender=request.user,
            notification_type='like',
            message='оценил(а) ваше видео',
            target_url=reverse('videos:home')
        )

        return JsonResponse({
            'status': 'success',
            'message': 'Тестовое уведомление о лайке создано!'
        })
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Ошибка: {str(e)}'
        })

@login_required
@require_POST
def create_subscribe_notification_view(request, user_id):
    """Тестовая функция для создания уведомления о подписке"""
    try:
        target_user = get_object_or_404(User, id=user_id)

        # Создаем тестовое уведомление о подписке
        notification = Notification.objects.create(
            recipient=target_user,
            sender=request.user,
            notification_type='subscribe',
            message='подписался(ась) на вас',
            target_url=reverse('users:profile', kwargs={'username': request.user.username})
        )

        return JsonResponse({
            'status': 'success',
            'message': 'Тестовое уведомление о подписке создано!'
        })
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'Ошибка: {str(e)}'
        })

@login_required
@require_POST
def delete_message(request, message_id):
    """Удаление сообщения"""
    try:
        message = get_object_or_404(Message, id=message_id)

        # Проверяем, что пользователь является отправителем или получателем
        if message.sender != request.user and message.recipient != request.user:
            return JsonResponse({
                'status': 'error',
                'message': 'Нет прав для удаления этого сообщения'
            }, status=403)

        # Удаляем сообщение полностью
        message.delete()

        return JsonResponse({
            'status': 'success',
            'message': 'Сообщение удалено'
        })

    except Exception as e:
        print(f"Ошибка удаления сообщения: {e}")
        return JsonResponse({
            'status': 'error',
            'message': f'Ошибка удаления: {str(e)}'
        }, status=500)

@login_required
@require_POST
def mark_messages_as_read(request, username):
    """Пометить все сообщения от пользователя как прочитанные"""
    try:
        sender = get_object_or_404(User, username=username)

        # Помечаем все сообщения от этого отправителя как прочитанные
        Message.objects.filter(
            recipient=request.user,
            sender=sender,
            is_read=False
        ).update(is_read=True)

        return JsonResponse({'status': 'success', 'message': 'Сообщения прочитаны'})

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)})
