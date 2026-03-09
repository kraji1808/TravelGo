"""User Model — Registration, Authentication, Profile Management"""
from datetime import datetime, timezone
import bcrypt
from werkzeug.security import check_password_hash
from models.db import get_db
from itsdangerous import URLSafeTimedSerializer
from config import Config


class User:
    """User model for authentication and profile management."""

    @staticmethod
    def create(name, email, password, phone='', role='user'):
        """Create a new user with hashed password."""
        db = get_db()
        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user = {
            'name': name,
            'email': email.lower().strip(),
            'password_hash': password_hash,
            'phone': phone,
            'role': role,
            'search_history': [],
            'created_at': datetime.now(timezone.utc)
        }
        return db.insert('users', user)

    @staticmethod
    def find_by_email(email):
        """Find user by email address."""
        db = get_db()
        return db.find_one('users', {'email': email.lower().strip()})

    @staticmethod
    def find_by_id(user_id):
        """Find user by ID."""
        db = get_db()
        return db.find_one('users', {'_id': str(user_id)})

    @staticmethod
    def verify_password(user, password):
        """Verify password against stored hash."""
        if not user or not user.get('password_hash'):
            return False

        stored_hash = user['password_hash']
        if stored_hash.startswith('$2a$') or stored_hash.startswith('$2b$') or stored_hash.startswith('$2y$'):
            try:
                return bcrypt.checkpw(password.encode('utf-8'), stored_hash.encode('utf-8'))
            except ValueError:
                return False

        if check_password_hash(stored_hash, password):
            # Seamless hash upgrade on successful legacy login
            db = get_db()
            db.update_first(
                'users',
                {'_id': user['_id']},
                set_values={'password_hash': bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')}
            )
            return True
        return False

    @staticmethod
    def update_profile(user_id, data):
        """Update user profile fields."""
        db = get_db()
        allowed = {'name', 'phone'}
        update = {k: v for k, v in data.items() if k in allowed}
        if update:
            db.update_first('users', {'_id': str(user_id)}, set_values=update)
        return User.find_by_id(user_id)

    @staticmethod
    def update_password(user_id, new_password):
        """Set a new hashed password for the user."""
        db = get_db()
        password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        db.update_first('users', {'_id': str(user_id)}, set_values={'password_hash': password_hash})

    @staticmethod
    def generate_reset_token(email):
        """Generate a timed password-reset token."""
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        return s.dumps(email, salt='password-reset')

    @staticmethod
    def verify_reset_token(token, max_age=1800):
        """Verify a password-reset token (valid for 30 min). Returns email or None."""
        s = URLSafeTimedSerializer(Config.SECRET_KEY)
        try:
            email = s.loads(token, salt='password-reset', max_age=max_age)
            return email
        except Exception:
            return None

    @staticmethod
    def add_search_history(user_id, search_data):
        """Track user search history for recommendations."""
        db = get_db()
        db.update_first(
            'users',
            {'_id': str(user_id)},
            push_values={
                'search_history': {
                    '$each': [search_data],
                    '$slice': -50
                }
            }
        )

    @staticmethod
    def get_all_users(page=1, per_page=20):
        """Get paginated list of all users (admin)."""
        db = get_db()
        skip = (page - 1) * per_page
        users = db.find_many('users', sort_by='created_at', sort_order=-1, skip=skip, limit=per_page)
        for user in users:
            user.pop('password_hash', None)
        total = db.count('users', {})
        return users, total

    @staticmethod
    def block_user(user_id, blocked=True):
        """Block or unblock a user (admin)."""
        db = get_db()
        db.update_first('users', {'_id': str(user_id)}, set_values={'blocked': blocked})

    @staticmethod
    def count():
        """Get total user count."""
        db = get_db()
        return db.count('users', {})
