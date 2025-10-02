# users/utils.py
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import json


def send_notification(user_id, notification_data):
    """Отправить уведомление через WebSocket"""
    try:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'notifications_{user_id}',
            {
                'type': 'send_notification',
                'notification': notification_data
            }
        )
        return True
    except Exception as e:
        print(f"Error sending notification via WebSocket: {e}")
        return False


def create_message_notification(sender, recipient, message_content, file_name=None):
    """Создать уведомление о новом сообщении"""
    from .models import Notification
    from django.urls import reverse

    # Создаем текст уведомления
    if message_content:
        notification_text = f'отправил(а) вам сообщение: {message_content[:30]}...' if len(
            message_content) > 30 else f'отправил(а) вам сообщение: {message_content}'
    elif file_name:
        notification_text = f'отправил(а) вам файл: {file_name}'
    else:
        notification_text = 'отправил(а) вам сообщение'

    # Создаем уведомление в базе
    notification = Notification.objects.create(
        recipient=recipient,
        sender=sender,
        notification_type='message',
        message=notification_text,
        target_url=reverse('users:chat', kwargs={'username': sender.username})
    )

    # Подготавливаем данные для WebSocket
    notification_data = {
        'id': notification.id,
        'type': 'message',
        'sender_name': sender.username,
        'sender_avatar': sender.profile.avatar.url if hasattr(sender, 'profile') and sender.profile.avatar else None,
        'sender_verified': sender.profile.is_verified if hasattr(sender, 'profile') else False,
        'message': notification_text,
        'target_url': reverse('users:chat', kwargs={'username': sender.username}),
        'timestamp': notification.created_at.isoformat(),
    }

    # Отправляем через WebSocket
    send_notification(recipient.id, notification_data)

    return notification