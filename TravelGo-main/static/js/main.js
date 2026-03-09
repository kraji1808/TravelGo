/* ─── Main JavaScript — TravelGo ─── */

// ─── Navbar scroll effect ───
window.addEventListener('scroll', () => {
    const navbar = document.getElementById('navbar');
    if (navbar) {
        navbar.classList.toggle('scrolled', window.scrollY > 50);
    }
});

// ─── Mobile menu toggle ───
function toggleMenu() {
    const hamburger = document.getElementById('hamburger');
    const navLinks = document.getElementById('navLinks');
    hamburger.classList.toggle('active');
    navLinks.classList.toggle('active');
}

// ─── Flash message auto-dismiss ───
document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        const flashContainer = document.getElementById('flashContainer');
        if (flashContainer) {
            flashContainer.style.transition = 'opacity 0.5s';
            flashContainer.style.opacity = '0';
            setTimeout(() => flashContainer.remove(), 500);
        }
    }, 5000);
});

// ─── WebSocket Notifications ───
let socket = null;
function initSocket(userId) {
    if (!userId) return;
    try {
        socket = io();
        socket.on('connect', () => {
            socket.emit('join', { user_id: userId });
        });
        socket.on('notification', (data) => {
            showToast(data.type, data.message);
            updateNotificationBadge();
        });
    } catch(e) {
        console.log('WebSocket not available');
    }
}

// ─── Toast Notifications ───
function showToast(type, message) {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const icons = {
        'booking_confirmed': '✅',
        'seat_alert': '⚠️',
        'price_alert': '💰',
        'trip_reminder': '🔔',
        'info': 'ℹ️'
    };

    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.innerHTML = `
        <div class="toast-title">${icons[type] || '🔔'} ${type.replace(/_/g, ' ').toUpperCase()}</div>
        <div class="toast-message">${message}</div>
    `;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.transition = 'all 0.4s ease';
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100px)';
        setTimeout(() => toast.remove(), 400);
    }, 5000);
}

// ─── Notification Badge ───
function updateNotificationBadge() {
    fetch('/notifications/unread-count')
        .then(r => r.json())
        .then(data => {
            const badge = document.getElementById('notifBadge');
            if (badge && data.count > 0) {
                badge.textContent = data.count > 9 ? '9+' : data.count;
                badge.classList.remove('hidden');
            }
        })
        .catch(() => {});
}

// ─── Show/Hide Loading ───
function showLoading() {
    const overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.classList.add('active');
}

function hideLoading() {
    const overlay = document.getElementById('loadingOverlay');
    if (overlay) overlay.classList.remove('active');
}

// ─── Format Currency ───
function formatCurrency(amount, currency = 'INR') {
    const symbols = { INR: '₹', USD: '$', EUR: '€', GBP: '£' };
    return `${symbols[currency] || '₹'}${parseFloat(amount).toLocaleString('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: 0 })}`;
}

// ─── Animate counters ───
function animateCounter(element, target, duration = 1500) {
    let start = 0;
    const step = target / (duration / 16);
    const timer = setInterval(() => {
        start += step;
        if (start >= target) {
            element.textContent = target.toLocaleString();
            clearInterval(timer);
        } else {
            element.textContent = Math.floor(start).toLocaleString();
        }
    }, 16);
}

// ─── Initialize on page load ───
document.addEventListener('DOMContentLoaded', () => {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.content : '';

    if (csrfToken) {
        document.querySelectorAll('form').forEach(form => {
            if (!form.querySelector('input[name="csrf_token"]')) {
                const input = document.createElement('input');
                input.type = 'hidden';
                input.name = 'csrf_token';
                input.value = csrfToken;
                form.appendChild(input);
            }
        });

        const nativeFetch = window.fetch;
        window.fetch = function(input, init = {}) {
            const reqInit = { ...init };
            reqInit.headers = new Headers(reqInit.headers || {});
            if (!reqInit.headers.get('X-CSRF-Token')) {
                reqInit.headers.set('X-CSRF-Token', csrfToken);
            }
            return nativeFetch(input, reqInit);
        };
    }

    // Init WebSocket if logged in
    const userMeta = document.querySelector('meta[name="user-id"]');
    if (userMeta) {
        initSocket(userMeta.content);
        updateNotificationBadge();
    }

    // Animate stat counters on scroll
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const target = parseInt(entry.target.dataset.target);
                if (!isNaN(target)) {
                    animateCounter(entry.target, target);
                }
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    document.querySelectorAll('.stat-value[data-target]').forEach(el => observer.observe(el));
});
