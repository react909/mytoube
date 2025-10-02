// users/static/users/js/chat.js
class SimpleChat {
    constructor() {
        this.chatBox = document.getElementById('chat-box');
        this.chatForm = document.getElementById('chat-form');
        this.chatInput = document.getElementById('chat-input');
        this.fileInput = document.getElementById('file-input');
        this.sendBtn = document.getElementById('send-btn');

        this.csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;
        this.chatUser = window.location.pathname.split('/').filter(Boolean).pop();

        this.init();
    }

    init() {
        this.setupEventListeners();
        this.scrollToBottom();
    }

    setupEventListeners() {
        // Отправка формы - ПРОСТО И БЕЗ АЛЕРТОВ
        this.chatForm.addEventListener('submit', (e) => {
            e.preventDefault();
            this.sendMessage();
        });

        // Прикрепление файлов
        document.getElementById('attach-btn').addEventListener('click', () => {
            this.fileInput.click();
        });

        this.fileInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.sendMessage();
            }
        });

        // Enter для отправки
        this.chatInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        this.chatInput.focus();
    }

  async sendMessage() {
    const content = this.chatInput.value.trim();
    const file = this.fileInput.files[0];

    if (!content && !file) return;

    // Блокируем кнопку
    this.sendBtn.disabled = true;
    this.sendBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';

    const formData = new FormData();
    if (content) formData.append('content', content);
    if (file) formData.append('file', file);

    try {
        const response = await fetch(`/users/chat/${this.chatUser}/send/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': this.csrfToken,
            },
            body: formData
        });

        const data = await response.json();

        if (data.status === 'success') {
            // ✅ ПРАВИЛЬНО ДОБАВЛЯЕМ СООБЩЕНИЕ
            this.appendMessage(data.message, false);

            // ОЧИСТКА ИНПУТА
            this.chatInput.value = '';
            this.fileInput.value = '';

        } else {
            console.log('Ошибка отправки:', data.message);
            this.showLocalMessage(content, file);
        }

    } catch (error) {
        console.log('Ошибка сети:', error);
        this.showLocalMessage(content, file);

    } finally {
        // Разблокируем кнопку
        this.sendBtn.disabled = false;
        this.sendBtn.innerHTML = '<i class="fas fa-paper-plane"></i>';
    }
}

    showLocalMessage(content, file) {
        // Показываем сообщение локально
        if (content || file) {
            this.appendMessage({
                id: 'temp_' + Date.now(),
                content: content,
                file_url: file ? URL.createObjectURL(file) : null,
                sender_username: 'Вы',
                timestamp: new Date().toLocaleTimeString('ru-RU', {
                    hour: '2-digit',
                    minute: '2-digit'
                }),
                status: 'sent'
            }, false);

            // Очищаем инпут
            this.chatInput.value = '';
            this.fileInput.value = '';
        }
    }

 appendMessage(messageData, isReceived) {
    // Убираем "нет сообщений"
    const noMessages = this.chatBox.querySelector('.no-messages');
    if (noMessages) noMessages.remove();

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${isReceived ? 'received' : 'sent'}`;
    messageDiv.setAttribute('data-message-id', messageData.id);

    const isCurrentUser = !isReceived;

    // ✅ ИСПОЛЬЗУЕМ РЕАЛЬНЫЕ АВАТАРКИ ИЗ ДАННЫХ СЕРВЕРА
    const currentUserAvatar = messageData.sender_avatar ?
        `<img src="${messageData.sender_avatar}" class="message-avatar" alt="${messageData.sender_username}">` :
        '<div class="default-avatar small"><i class="fas fa-user"></i></div>';

    // Для теста - используем дефолтные аватарки
    const senderAvatarHTML = `<div class="message-avatar-container">${currentUserAvatar}</div>`;
    const receiverAvatarHTML = `<div class="message-avatar-container"><div class="default-avatar small"><i class="fas fa-user"></i></div></div>`;

    let fileHtml = '';
    if (messageData.file_url) {
        const isVideo = messageData.file_url.toLowerCase().match(/\.(mp4|webm|ogg)$/);
        fileHtml = isVideo ?
            `<div class="message-file"><video controls class="media-content"><source src="${messageData.file_url}"></video></div>` :
            `<div class="message-file"><img src="${messageData.file_url}" class="media-content" loading="lazy"></div>`;
    }

    // ✅ МЕНЮ ДЛЯ СВОИХ СООБЩЕНИЙ
    const menuHTML = !isReceived ? `
        <div class="message-menu">
            <button class="message-menu-btn" onclick="toggleMessageMenu('${messageData.id}')">
                <i class="fas fa-ellipsis-v"></i>
            </button>
            <div class="message-menu-dropdown" id="menu-${messageData.id}">
                <button onclick="copyMessage('${messageData.id}')" class="menu-item">
                    <i class="fas fa-copy"></i> Копировать
                </button>
                <button onclick="deleteMessage('${messageData.id}')" class="menu-item text-danger">
                    <i class="fas fa-trash"></i> Удалить
                </button>
            </div>
        </div>
    ` : '';

    // ✅ ПРАВИЛЬНЫЙ ПОРЯДОК ЭЛЕМЕНТОВ
    messageDiv.innerHTML = isReceived ? `
        <!-- СООБЩЕНИЕ ОТ ДРУГОГО ЧЕЛОВЕКА -->
        ${receiverAvatarHTML}
        <div class="message-bubble">
            <div class="message-author">
                @${messageData.sender_username}
            </div>
            ${messageData.content ? `<p class="message-text">${messageData.content}</p>` : ''}
            ${fileHtml}
            <div class="message-time">
                ${messageData.timestamp}
            </div>
        </div>
    ` : `
        <!-- МОЁ СООБЩЕНИЕ -->
        <div class="message-bubble">
            ${messageData.content ? `<p class="message-text">${messageData.content}</p>` : ''}
            ${fileHtml}
            <div class="message-time">
                ${messageData.timestamp}
                <span class="message-status">${messageData.status || '✓✓'}</span>
            </div>
        </div>
        ${menuHTML}
        ${senderAvatarHTML}
    `;

    this.chatBox.appendChild(messageDiv);
    this.scrollToBottom();

    // Анимация
    messageDiv.style.opacity = '0';
    messageDiv.style.transform = 'translateY(20px)';
    setTimeout(() => {
        messageDiv.style.transition = 'all 0.3s ease';
        messageDiv.style.opacity = '1';
        messageDiv.style.transform = 'translateY(0)';
    }, 10);
}

    scrollToBottom() {
        setTimeout(() => {
            this.chatBox.scrollTop = this.chatBox.scrollHeight;
        }, 100);
    }
}

// Запускаем чат
document.addEventListener('DOMContentLoaded', () => {
    window.chat = new SimpleChat();
});


function toggleMessageMenu(messageId) {
    const menu = document.getElementById(`menu-${messageId}`);
    menu.classList.toggle('show');

    // Закрываем другие открытые меню
    document.querySelectorAll('.message-menu-dropdown').forEach(otherMenu => {
        if (otherMenu.id !== `menu-${messageId}`) {
            otherMenu.classList.remove('show');
        }
    });
}

// Удаление сообщения
function deleteMessage(messageId) {
    if (confirm('Удалить это сообщение?')) {
        fetch(`/users/message/${messageId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': '{{ csrf_token }}',
                'Content-Type': 'application/json',
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                document.getElementById(`message-${messageId}`).remove();
            } else {
                alert('Ошибка: ' + data.message);
            }
        })
        .catch(error => {
            alert('Ошибка сети');
        });
    }
}

// Копирование сообщения
function copyMessage(messageId) {
    const messageText = document.querySelector(`#message-${messageId} .message-text`).textContent;
    navigator.clipboard.writeText(messageText).then(() => {
        alert('Сообщение скопировано!');
    });
}

// Закрытие меню при клике вне его
document.addEventListener('click', function(event) {
    if (!event.target.closest('.message-menu')) {
        document.querySelectorAll('.message-menu-dropdown').forEach(menu => {
            menu.classList.remove('show');
        });
    }
});

// Функции для меню сообщений
function toggleMessageMenu(messageId) {
    const menu = document.getElementById(`menu-${messageId}`);
    const allMenus = document.querySelectorAll('.message-menu-dropdown');

    // Закрываем все другие меню
    allMenus.forEach(otherMenu => {
        if (otherMenu.id !== `menu-${messageId}`) {
            otherMenu.classList.remove('show');
        }
    });

    // Открываем/закрываем текущее меню
    menu.classList.toggle('show');
}

// Удаление сообщения
function deleteMessage(messageId) {
    if (confirm('Удалить это сообщение?')) {
        fetch(`/users/message/${messageId}/delete/`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': CSRF_TOKEN,
                'Content-Type': 'application/json',
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                // Удаляем сообщение из DOM
                const messageElement = document.querySelector(`[data-message-id="${messageId}"]`);
                if (messageElement) {
                    messageElement.remove();
                }
                showNotification('Сообщение удалено', 'success');
            } else {
                showNotification('Ошибка: ' + data.message, 'error');
            }
        })
        .catch(error => {
            showNotification('Ошибка сети', 'error');
            console.error('Error:', error);
        });
    }
}

// Копирование сообщения
function copyMessage(messageId) {
    const messageElement = document.querySelector(`[data-message-id="${messageId}"]`);
    const messageText = messageElement.querySelector('.message-text').textContent;

    navigator.clipboard.writeText(messageText).then(() => {
        showNotification('Сообщение скопировано!', 'success');
    }).catch(err => {
        // Fallback для старых браузеров
        const textArea = document.createElement('textarea');
        textArea.value = messageText;
        document.body.appendChild(textArea);
        textArea.select();
        document.execCommand('copy');
        document.body.removeChild(textArea);
        showNotification('Сообщение скопировано!', 'success');
    });
}

// Вспомогательная функция для уведомлений
function showNotification(message, type) {
    // Если уже есть уведомление - удаляем
    const existingNotification = document.querySelector('.message-notification');
    if (existingNotification) {
        existingNotification.remove();
    }

    const notification = document.createElement('div');
    notification.className = `message-notification alert alert-${type} position-fixed`;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        min-width: 200px;
    `;
    notification.innerHTML = `
        ${message}
        <button type="button" class="btn-close" onclick="this.parentElement.remove()"></button>
    `;
    document.body.appendChild(notification);

    setTimeout(() => {
        if (notification.parentElement) {
            notification.remove();
        }
    }, 3000);
}

// Закрытие меню при клике вне его
document.addEventListener('click', function(event) {
    if (!event.target.closest('.message-menu')) {
        document.querySelectorAll('.message-menu-dropdown').forEach(menu => {
            menu.classList.remove('show');
        });
    }
});



// После отправки сообщения - добавляем меню к новому сообщению
function addMenuToNewMessage(messageId) {
    // Ждем пока сообщение появится в DOM
    setTimeout(() => {
        const messageElement = document.querySelector(`[data-message-id="${messageId}"]`);
        if (messageElement && messageElement.classList.contains('sent')) {
            // Создаем меню для нового сообщения
            const menuHTML = `
                <div class="message-menu">
                    <button class="message-menu-btn" onclick="toggleMessageMenu(${messageId})">
                        <i class="fas fa-ellipsis-v"></i>
                    </button>
                    <div class="message-menu-dropdown" id="menu-${messageId}">
                        <button onclick="copyMessage(${messageId})" class="menu-item">
                            <i class="fas fa-copy"></i> Копировать
                        </button>
                        <button onclick="deleteMessage(${messageId})" class="menu-item text-danger">
                            <i class="fas fa-trash"></i> Удалить
                        </button>
                    </div>
                </div>
            `;

            // Добавляем меню перед аватаркой
            const avatarContainer = messageElement.querySelector('.message-avatar-container');
            if (avatarContainer) {
                avatarContainer.insertAdjacentHTML('beforebegin', menuHTML);
            }
        }
    }, 100);
}

fetch(`/users/chat/${CHAT_USER_USERNAME}/mark-read/`, {
    method: 'POST',
    headers: {
        'X-CSRFToken': CSRF_TOKEN,
        'Content-Type': 'application/json',
    }
});



