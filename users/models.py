import json

from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_GET
from django.utils import timezone
from django.urls import reverse


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(max_length=500, blank=True)
    website = models.URLField(blank=True)
    location = models.CharField(max_length=100, blank=True)

    # ✅ поле для галочки (верификации)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return self.user.username

    def subscribers_count(self):
        """Количество подписчиков"""
        return self.user.subscribers.count()

    def check_auto_verification(self):
        """Автоматическая верификация при 1000 подписчиков"""
        if self.subscribers_count() >= 1000 and not self.is_verified:
            self.is_verified = True
            self.save()
        return self.is_verified
    class Meta:
        permissions = [
            ("can_verify", "Может верифицировать пользователей"),
        ]


# Автоматически создаем профиль при создании пользователя
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()


class Subscription(models.Model):
    """Модель для подписок между пользователями"""
    subscriber = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscriptions'  # подписки пользователя
    )
    channel = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscribers'  # подписчики канала
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('subscriber', 'channel')  # уникальная подписка
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subscriber.username} подписан на {self.channel.username}"




class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField(blank=True, null=True)
    file = models.FileField(upload_to='chat_files/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.sender} -> {self.recipient}: {self.content[:20]}"

    def can_delete(self, user):
        """Проверяет, может ли пользователь удалить сообщение"""
        return self.sender == user or self.recipient == user

    @classmethod
    def get_unread_conversations(cls, user):
        """Получает список диалогов с непрочитанными сообщениями"""
        # Находим всех отправителей, которые писали пользователю
        senders = cls.objects.filter(recipient=user).values_list('sender', flat=True).distinct()

        unread_conversations = []
        for sender_id in senders:
            sender = User.objects.get(id=sender_id)
            unread_count = cls.objects.filter(recipient=user, sender=sender, is_read=False).count()
            if unread_count > 0:
                unread_conversations.append({
                    'sender': sender,
                    'unread_count': unread_count,
                    'last_message': cls.objects.filter(recipient=user, sender=sender).last()
                })

        return unread_conversations


@login_required
def chat_view(request, username):
    chat_user = get_object_or_404(User, username=username)

    if request.method == "POST":
        try:
            data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
            content = data.get('content')
            if content:
                message = Message.objects.create(sender=request.user, recipient=chat_user, content=content)
                return JsonResponse({
                    'success': True,
                    'message': {
                        'sender': request.user.username,
                        'content': content,
                        'timestamp': message.timestamp.strftime('%H:%M'),
                        'avatar': request.user.profile.avatar.url if hasattr(request.user, 'profile') and request.user.profile.avatar else '/static/chat/default_avatar.png',
                        'is_verified': request.user.profile.is_verified if hasattr(request.user, 'profile') else False
                    }
                })  # Возвращаем new message для live append
            return HttpResponseBadRequest('No content')
        except json.JSONDecodeError:
            return HttpResponseBadRequest('Invalid JSON')

    messages = Message.objects.filter(
        sender__in=[request.user, chat_user],
        recipient__in=[request.user, chat_user]
    ).order_by('timestamp')

    return render(request, 'chat/chat.html', {
        'chat_user': chat_user,
        'messages': messages,
    })


@login_required
@require_GET
def fetch_messages(request, username):
    chat_user = get_object_or_404(User, username=username)
    messages = Message.objects.filter(
        sender__in=[request.user, chat_user],
        recipient__in=[request.user, chat_user]
    ).order_by('timestamp')

    messages_list = [
        {
            'sender': m.sender.username,
            'content': m.content,
            'timestamp': m.timestamp.strftime('%H:%M'),
            'avatar': m.sender.profile.avatar.url if hasattr(m.sender, 'profile') and m.sender.profile.avatar else '/static/chat/default_avatar.png',  # Fallback аватар
            'is_verified': m.sender.profile.is_verified if hasattr(m.sender, 'profile') else False  # Галочка для дизайна
        } for m in messages
    ]
    return JsonResponse({'messages': messages_list})


class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('message', 'Сообщение'),
        ('like', 'Лайк'),
        ('subscribe', 'Подписка'),
        ('comment', 'Комментарий'),
        ('system', 'Системное'),
    )

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_notifications', null=True, blank=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    target_url = models.CharField(max_length=500, blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.sender.username if self.sender else 'System'} -> {self.recipient.username}: {self.message}"

    def get_absolute_url(self):
        """URL для перехода при клике на уведомление"""
        if self.target_url:
            return self.target_url

        if self.notification_type == 'message' and self.sender:
            return reverse('users:chat', kwargs={'username': self.sender.username})
        elif self.notification_type == 'subscribe' and self.sender:
            return reverse('users:profile', kwargs={'username': self.sender.username})
        elif self.notification_type == 'like':
            # Здесь должна быть ссылка на конкретное видео
            return reverse('videos:home')
        elif self.notification_type == 'comment':
            # Здесь должна быть ссылка на конкретный комментарий
            return reverse('videos:home')

        return reverse('users:notifications')

    @classmethod
    def get_grouped_notifications(cls, user):
        """Получает сгруппированные уведомления по отправителям с подсчетом НОВЫХ сообщений"""
        notifications = cls.objects.filter(recipient=user).order_by('-created_at')

        grouped = {}
        for notification in notifications:
            key = f"{notification.notification_type}_{notification.sender_id if notification.sender else 'system'}"

            if key not in grouped:
                # Для сообщений считаем только непрочитанные
                if notification.notification_type == 'message' and notification.sender:
                    unread_count = Message.objects.filter(
                        recipient=user,
                        sender=notification.sender,
                        is_read=False
                    ).count()
                    count = unread_count
                else:
                    count = 1

                grouped[key] = {
                    'notification': notification,
                    'count': count,
                    'latest_time': notification.created_at
                }
            else:
                # Увеличиваем счетчик только для НЕ сообщений
                if notification.notification_type != 'message':
                    grouped[key]['count'] += 1
                if notification.created_at > grouped[key]['latest_time']:
                    grouped[key]['latest_time'] = notification.created_at
                    grouped[key]['notification'] = notification

        return list(grouped.values())

    @classmethod
    def create_grouped_message_notification(cls, recipient, sender, message_count):
        """Создает групповое уведомление о сообщениях"""
        if message_count == 1:
            message_text = 'отправил(а) вам сообщение'
        else:
            message_text = f'отправил(а) вам {message_count} сообщений'

        # Удаляем старые уведомления от этого отправителя
        cls.objects.filter(
            recipient=recipient,
            sender=sender,
            notification_type='message',
            is_read=False
        ).delete()

        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type='message',
            message=message_text,
            target_url=reverse('users:chat', kwargs={'username': sender.username})
        )

    @classmethod
    def create_message_notification(cls, recipient, sender, message_content, file_name=None):
        """Создать уведомление о сообщении с подсчетом НОВЫХ сообщений"""
        # Считаем только непрочитанные сообщения от этого отправителя
        unread_count = Message.objects.filter(
            recipient=recipient,
            sender=sender,
            is_read=False
        ).count()

        if message_content:
            if unread_count > 1:
                notification_text = f'отправил вам {unread_count} сообщения'
            else:
                notification_text = 'отправил вам сообщение'
        elif file_name:
            if unread_count > 1:
                notification_text = f'отправил вам {unread_count} файлов'
            else:
                notification_text = 'отправил вам файл'
        else:
            if unread_count > 1:
                notification_text = f'отправил вам {unread_count} сообщений'
            else:
                notification_text = 'отправил вам сообщение'

        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type='message',
            message=notification_text,
            target_url=reverse('users:chat', kwargs={'username': sender.username})
        )


    @classmethod
    def create_like_notification(cls, recipient, sender, video):
        """Создать уведомление о лайке"""
        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type='like',
            message='оценил(а) ваше видео',
            target_url=reverse('videos:video_detail', kwargs={'pk': video.id}) if video else reverse('videos:home')
        )

    @classmethod
    def create_subscribe_notification(cls, recipient, sender):
        """Создать уведомление о подписке"""
        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type='subscribe',
            message='подписался(ась) на вас',
            target_url=reverse('users:profile', kwargs={'username': sender.username})
        )

    @classmethod
    def create_comment_notification(cls, recipient, sender, video, comment_text):
        """Создать уведомление о комментарии"""
        return cls.objects.create(
            recipient=recipient,
            sender=sender,
            notification_type='comment',
            message=f'прокомментировал(а) ваше видео: {comment_text[:30]}...',
            target_url=reverse('videos:video_detail', kwargs={'pk': video.id}) if video else reverse('videos:home')
        )

    @classmethod
    def get_unread_count(cls, user):
        """Получить количество непрочитанных уведомлений"""
        return cls.objects.filter(recipient=user, is_read=False).count()

    @classmethod
    def get_recent_notifications(cls, user, limit=10):
        """Получить последние уведомления"""
        return cls.objects.filter(recipient=user)[:limit]




