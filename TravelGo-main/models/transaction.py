"""Transaction Model — Payments, Refunds, History"""
from datetime import datetime, timezone
from models.db import get_db


class Transaction:
    """Transaction model for payment simulation."""

    @staticmethod
    def create(user_id, booking_id, amount, status='pending', payment_method='card'):
        """Create a new transaction."""
        db = get_db()
        txn = {
            'user_id': str(user_id),
            'booking_id': str(booking_id),
            'amount': amount,
            'status': status,
            'payment_method': payment_method,
            'transaction_ref': Transaction._generate_ref(),
            'timestamp': datetime.now(timezone.utc)
        }
        return db.insert('transactions', txn)

    @staticmethod
    def _generate_ref():
        """Generate transaction reference."""
        import random
        import string
        return 'TXN' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

    @staticmethod
    def update_status(txn_id, status):
        """Update transaction status."""
        db = get_db()
        db.update_first(
            'transactions',
            {'_id': str(txn_id)},
            set_values={'status': status, 'updated_at': datetime.now(timezone.utc)}
        )

    @staticmethod
    def get_user_transactions(user_id, page=1, per_page=10):
        """Get transactions for a user."""
        db = get_db()
        skip = (page - 1) * per_page
        txns = db.find_many(
            'transactions',
            filters={'user_id': str(user_id)},
            sort_by='timestamp',
            sort_order=-1,
            skip=skip,
            limit=per_page,
        )
        total = db.count('transactions', {'user_id': str(user_id)})
        return txns, total

    @staticmethod
    def create_refund(booking_id, amount):
        """Create a refund transaction."""
        db = get_db()
        # Find original transaction
        original = db.find_one('transactions', {'booking_id': str(booking_id), 'status': 'success'})
        if original:
            refund = {
                'user_id': original['user_id'],
                'booking_id': str(booking_id),
                'amount': -amount,
                'status': 'refunded',
                'payment_method': 'refund',
                'transaction_ref': Transaction._generate_ref(),
                'original_txn_id': original['_id'],
                'timestamp': datetime.now(timezone.utc)
            }
            return db.insert('transactions', refund)
        return None

    @staticmethod
    def count():
        """Count total transactions."""
        db = get_db()
        return db.count('transactions', {})
