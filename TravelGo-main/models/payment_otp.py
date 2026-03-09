"""Payment OTP model helpers."""
from datetime import datetime, timezone, timedelta
from secrets import randbelow
from models.db import get_db


class PaymentOTP:
    """Payment OTP storage and verification rules."""

    MAX_ATTEMPTS = 3
    EXPIRY_MINUTES = 2

    @staticmethod
    def generate_otp_code():
        """Generate a secure 6-digit numeric OTP."""
        return f"{randbelow(900000) + 100000}"

    @staticmethod
    def create_or_replace(user_id, booking_id, payment_method='card'):
        """Create or replace OTP for booking and user."""
        db = get_db()
        otp_code = PaymentOTP.generate_otp_code()
        expiry_time = datetime.now(timezone.utc) + timedelta(minutes=PaymentOTP.EXPIRY_MINUTES)
        db.update_first(
            'payment_otps',
            {'booking_id': str(booking_id), 'user_id': str(user_id)},
            set_values={
                'otp_code': otp_code,
                'payment_method': payment_method,
                'expiry_time': expiry_time,
                'is_verified': False,
                'attempts': 0,
                'updated_at': datetime.now(timezone.utc),
            },
            set_on_insert={'created_at': datetime.now(timezone.utc)},
            upsert=True,
        )
        return {'otp_code': otp_code, 'expiry_time': expiry_time}

    @staticmethod
    def find(user_id, booking_id):
        """Find OTP record for user and booking."""
        db = get_db()
        return db.find_one('payment_otps', {'booking_id': str(booking_id), 'user_id': str(user_id)})

    @staticmethod
    def mark_verified(user_id, booking_id):
        """Mark an OTP as verified."""
        db = get_db()
        db.update_first(
            'payment_otps',
            {'booking_id': str(booking_id), 'user_id': str(user_id)},
            set_values={'is_verified': True, 'updated_at': datetime.now(timezone.utc)}
        )

    @staticmethod
    def increment_attempts(user_id, booking_id):
        """Increment OTP attempts count and return updated count."""
        db = get_db()
        updated = db.update_first(
            'payment_otps',
            {'booking_id': str(booking_id), 'user_id': str(user_id)},
            inc_values={'attempts': 1},
            set_values={'updated_at': datetime.now(timezone.utc)}
        )
        if not updated:
            return PaymentOTP.MAX_ATTEMPTS
        return int(updated.get('attempts', 0))

    @staticmethod
    def delete(user_id, booking_id):
        """Delete OTP record after use or expiry."""
        db = get_db()
        db.delete_first('payment_otps', {'booking_id': str(booking_id), 'user_id': str(user_id)})

    @staticmethod
    def is_expired(otp_doc):
        """Return True when OTP is expired."""
        if not otp_doc:
            return True
        expiry_time = otp_doc.get('expiry_time')
        if not expiry_time:
            return True
        if expiry_time.tzinfo is None:
            expiry_time = expiry_time.replace(tzinfo=timezone.utc)
        return expiry_time <= datetime.now(timezone.utc)
