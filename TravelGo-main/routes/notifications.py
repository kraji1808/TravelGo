"""Notification Routes — Real-Time WebSocket Notifications (Session-based)"""
from flask import Blueprint, render_template, session, jsonify
from flask_socketio import emit, join_room
from models.db import get_db
from datetime import datetime, timezone

notifications_bp = Blueprint('notifications', __name__, url_prefix='/notifications')


def register_socketio_events(socketio):
    @socketio.on('connect')
    def handle_connect():
        emit('connected', {'message': 'Connected to TravelGo notifications'})

    @socketio.on('join')
    def handle_join(data):
        user_id = data.get('user_id')
        if user_id:
            join_room(f'user_{user_id}')
            emit('joined', {'message': 'Joined notification room'})

    @socketio.on('disconnect')
    def handle_disconnect():
        pass


def send_notification(socketio, user_id, notification_type, message, data=None):
    db = get_db()
    notif = {
        'user_id': str(user_id),
        'type': notification_type,
        'message': message,
        'data': data or {},
        'read': False,
        'created_at': datetime.now(timezone.utc)
    }
    db.insert('notifications', notif)
    socketio.emit('notification', {
        'type': notification_type,
        'message': message,
        'data': data or {},
        'timestamp': datetime.now(timezone.utc).isoformat()
    }, room=f'user_{user_id}')


@notifications_bp.route('/')
def list_notifications():
    user_id = session.get('user_id')
    if not user_id:
        from flask import redirect, url_for
        return redirect(url_for('auth.login'))
    db = get_db()
    notifs = db.find_many('notifications', {'user_id': str(user_id)}, sort_by='created_at', sort_order=-1, limit=50)
    for n in notifs:
        n['_id'] = str(n['_id'])
        n['user_id'] = str(n['user_id'])
    return render_template('extras/notifications.html', notifications=notifs)


@notifications_bp.route('/mark-read', methods=['POST'])
def mark_read():
    user_id = session.get('user_id')
    if not user_id:
        return {'success': False}, 401
    db = get_db()
    db.update_many('notifications', {'user_id': str(user_id), 'read': False}, set_values={'read': True})
    return {'success': True}


@notifications_bp.route('/unread-count')
def unread_count():
    user_id = session.get('user_id')
    if not user_id:
        return {'count': 0}
    db = get_db()
    count = db.count('notifications', {'user_id': str(user_id), 'read': False})
    return {'count': count}
