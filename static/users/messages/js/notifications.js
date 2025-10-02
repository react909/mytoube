// users/static/users/js/notifications.js
class NotificationsManager {
    constructor() {
        this.notificationsList = document.getElementById('notifications-list');
        this.filterButtons = document.querySelectorAll('.filter-btn');
        this.markAllReadBtn = document.getElementById('mark-all-read');
        this.settingsBtn = document.getElementById('settings-btn');

        this.currentFilter = 'all';
        this.csrfToken = this.getCsrfToken();

        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupFilters();
        this.setupWebSocket();
    }

    setupEventListeners() {
        // Отметить все как прочитанные
        if (this.markAllReadBtn) {
            this.markAllReadBtn.addEventListener('click', () => {
                this.markAllAsRead();
            });
        }

        // Настройки уведомлений
        if (this.settingsBtn) {
            this.settingsBtn.addEventListener('click', () => {
                this.openSettings();
            });
        }

        // Клик по уведомлению
        if (this.notificationsList) {
            this.notificationsList.addEventListener('click', (e) => {
                const notificationItem = e.target.closest('.notification-item');
                if (notificationItem && !e.target.closest('.notification-actions')) {
                    this.handleNotificationClick(notificationItem);
                }
            });
        }
    }

    setupFilters() {
        this.filterButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                const filter = btn.dataset.filter;
                this.applyFilter(filter);

                // Обновляем активную кнопку
                this.filterButtons.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
            });
        });
    }

    applyFilter(filter) {
        this.currentFilter = filter;
        const items = this.notificationsList.querySelectorAll('.notification-item');

        items.forEach(item => {
            const type = item.dataset.type;
            const isRead = !item.classList.contains('unread');

            let shouldShow = true;

            switch (filter) {
                case 'unread':
                    shouldShow = !isRead;
                    break;
                case 'messages':
                    shouldShow = type === 'message';
                    break;
                case 'likes':
                    shouldShow = type === 'like';
                    break;
                case 'subscriptions':
                    shouldShow = type === 'subscribe';
                    break;
                case 'comments':
                    shouldShow = type === 'comment';
                    break;
                case 'all':
                default:
                    shouldShow = true;
            }

            item.style.display = shouldShow ? 'flex' : 'none';
        });

        this.checkEmptyState();
    }

    checkEmptyState() {
        const visibleItems = Array.from(this.notificationsList.querySelectorAll('.notification-item'))
            .filter(item => item.style.display !== 'none');
        const existingEmptyState = this.notificationsList.querySelector('.no-notifications');

        if (visibleItems.length === 0 && !existingEmptyState) {
            const emptyState = document.createElement('div');
            emptyState.className = 'no-notifications';
            emptyState.innerHTML = `
                <div class="empty-icon">🔔</div>
                <h3>Нет уведомлений</h3>
                <p>Попробуйте изменить фильтр</p>
            `;
            this.notificationsList.appendChild(emptyState);
        } else if (visibleItems.length > 0 && existingEmptyState) {
            existingEmptyState.remove();
        }
    }

    async handleNotificationClick(notificationItem) {
        const notificationId = notificationItem.dataset.notificationId;

        // Помечаем как прочитанное
        if (notificationItem.classList.contains('unread')) {
            await this.markNotificationAsRead(notificationId);
            notificationItem.classList.remove('unread');

            const unreadDot = notificationItem.querySelector('.unread-dot');
            if (unreadDot) {
                unreadDot.remove();
            }

            this.updateBadgeCount(-1);
        }
    }

    async markNotificationAsRead(notificationId) {
        try {
            const response = await fetch(`/users/notifications/${notificationId}/read/`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.csrfToken,
                    'Content-Type': 'application/json'
                }
            });

            return response.ok;
        } catch (error) {
            console.error('Error marking notification as read:', error);
            return false;
        }
    }

    async markAllAsRead() {
        try {
            const response = await fetch('/users/notifications/mark-all-read/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.csrfToken,
                    'Content-Type': 'application/json'
                }
            });

            if (response.ok) {
                const data = await response.json();
                this.markAllAsReadUI();
                this.showToast('✅ ' + data.message);
            }
        } catch (error) {
            console.error('Error marking all notifications as read:', error);
            this.showToast('❌ Ошибка при обновлении уведомлений');
        }
    }

    markAllAsReadUI() {
        const unreadItems = this.notificationsList.querySelectorAll('.notification-item.unread');
        const unreadCount = unreadItems.length;

        unreadItems.forEach(item => {
            item.classList.remove('unread');
            const unreadDot = item.querySelector('.unread-dot');
            if (unreadDot) {
                unreadDot.remove();
            }
        });

        this.updateBadgeCount(-unreadCount);
    }

    updateBadgeCount(change) {
        // Обновляем badge в навбаре
        const badge = document.querySelector('.nav-link .badge');
        if (badge) {
            let currentCount = parseInt(badge.textContent) || 0;
            currentCount = Math.max(0, currentCount + change);

            if (currentCount > 0) {
                badge.textContent = currentCount;
                badge.style.display = 'inline';
            } else {
                badge.style.display = 'none';
            }
        }

        this.updatePageTitle();
    }

    updatePageTitle() {
        const badge = document.querySelector('.nav-link .badge');
        const count = badge ? parseInt(badge.textContent) || 0 : 0;
        const baseTitle = 'Уведомления';

        if (count > 0) {
            document.title = `(${count}) ${baseTitle}`;
        } else {
            document.title = baseTitle;
        }
    }

    setupWebSocket() {
        // WebSocket для реальных уведомлений
        // Будет добавлен позже
    }

    addNewNotification(notificationData) {
        const noNotifications = this.notificationsList.querySelector('.no-notifications');
        if (noNotifications) {
            noNotifications.remove();
        }

        const notificationItem = this.createNotificationElement(notificationData);
        this.notificationsList.insertBefore(notificationItem, this.notificationsList.firstChild);

        this.applyFilter(this.currentFilter);

        notificationItem.classList.add('new');
        setTimeout(() => {
            notificationItem.classList.remove('new');
        }, 2000);

        this.playNotificationSound();
        this.showToastNotification(notificationData);
    }

    createNotificationElement(notification) {
        const item = document.createElement('a');
        item.className = `notification-item unread`;
        item.href = notification.target_url || '#';
        item.dataset.notificationId = notification.id;
        item.dataset.type = notification.type;

        const avatarHtml = notification.sender_avatar ?
            `<img src="${notification.sender_avatar}" alt="avatar">` :
            `<div class="default-avatar"><i class="fas fa-user"></i></div>`;

        let actionButton = '';
        switch (notification.type) {
            case 'message':
                actionButton = `<button class="btn-reply" onclick="location.href='/users/chat/${notification.sender_name}/'">💬</button>`;
                break;
            case 'like':
                actionButton = `<button class="btn-view" onclick="location.href='${notification.target_url}'">👁️</button>`;
                break;
            case 'subscribe':
                actionButton = `<button class="btn-profile" onclick="location.href='/users/profile/${notification.sender_name}/'">👤</button>`;
                break;
        }

        item.innerHTML = `
            <div class="notification-avatar">
                ${avatarHtml}
            </div>
            <div class="notification-content">
                <div class="notification-text">
                    <span class="sender-name">
                        ${notification.sender_name}
                        ${notification.sender_verified ? '<img src="/static/images/verified.png" alt="✓" class="verified-badge">' : ''}
                    </span>
                    ${notification.message}
                    ${notification.preview ? `<span class="notification-preview">"${notification.preview}"</span>` : ''}
                </div>
                <div class="notification-meta">
                    <span class="notification-time">только что</span>
                    <span class="unread-dot"></span>
                </div>
            </div>
            <div class="notification-actions">
                ${actionButton}
            </div>
        `;

        return item;
    }

    playNotificationSound() {
        // Простой звук уведомления
        try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();

            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);

            oscillator.frequency.setValueAtTime(800, audioContext.currentTime);
            oscillator.frequency.setValueAtTime(600, audioContext.currentTime + 0.1);

            gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
            gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.2);

            oscillator.start(audioContext.currentTime);
            oscillator.stop(audioContext.currentTime + 0.2);
        } catch (error) {
            // Audio context не поддерживается
        }
    }

    showToastNotification(notification) {
        const toast = document.createElement('div');
        toast.className = 'notification-toast';

        const avatarHtml = notification.sender_avatar ?
            `<img src="${notification.sender_avatar}" alt="avatar">` :
            `<div class="default-avatar">${notification.sender_name[0].toUpperCase()}</div>`;

        toast.innerHTML = `
            <div class="toast-avatar">
                ${avatarHtml}
            </div>
            <div class="toast-content">
                <strong>${notification.sender_name}</strong>
                <span>${notification.message}</span>
            </div>
        `;

        document.body.appendChild(toast);

        setTimeout(() => toast.classList.add('show'), 100);

        setTimeout(() => {
            toast.classList.remove('show');
            setTimeout(() => toast.remove(), 300);
        }, 5000);

        toast.addEventListener('click', () => {
            window.location.href = notification.target_url || '#';
        });
    }

    showToast(message) {
        // Простой toast для сообщений
        const toast = document.createElement('div');
        toast.className = 'notification-toast';
        toast.innerHTML = `
            <div class="toast-content">
                <span>${message}</span>
            </div>
        `;

        document.body.appendChild(toast);
        setTimeout(() => toast.classList.add('show'), 100);

        setTimeout(() => {
            toast.classList.remove('show');
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    getCsrfToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    }

    openSettings() {
        this.showToast('⚙️ Настройки уведомлений будут добавлены позже');
    }
}

// Инициализация когда DOM загружен
document.addEventListener('DOMContentLoaded', () => {
    window.notificationsManager = new NotificationsManager();
});

async handleNotificationClick(notificationItem) {
    const notificationId = notificationItem.dataset.notificationId;
    const notificationType = notificationItem.dataset.type;

    // Помечаем как прочитанное
    if (notificationItem.classList.contains('unread')) {
        await this.markNotificationAsRead(notificationId);
        notificationItem.classList.remove('unread');

        const unreadDot = notificationItem.querySelector('.unread-dot');
        const unreadIndicator = notificationItem.querySelector('.unread-indicator');
        if (unreadDot) unreadDot.remove();
        if (unreadIndicator) unreadIndicator.remove();

        this.updateBadgeCount(-1);
    }

    // Переходим по ссылке
    const url = notificationItem.querySelector('.notification-content').getAttribute('onclick')?.match(/'([^']+)'/)?.[1];
    if (url) {
        window.location.href = url;
    }
}

setupFilters() {
    this.filterButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const filter = btn.dataset.filter;
            this.applyFilter(filter);

            // Обновляем активную кнопку
            this.filterButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        });
    });
}

applyFilter(filter) {
    this.currentFilter = filter;
    const items = this.notificationsList.querySelectorAll('.notification-item');

    items.forEach(item => {
        const type = item.dataset.type;
        const isRead = !item.classList.contains('unread');

        let shouldShow = true;

        switch (filter) {
            case 'unread':
                shouldShow = !isRead;
                break;
            case 'messages':
                shouldShow = type === 'message';
                break;
            case 'likes':
                shouldShow = type === 'like';
                break;
            case 'subscriptions':
                shouldShow = type === 'subscribe';
                break;
            case 'comments':
                shouldShow = type === 'comment';
                break;
            case 'all':
            default:
                shouldShow = true;
        }

        item.style.display = shouldShow ? 'flex' : 'none';
    });

    this.checkEmptyState();
}

