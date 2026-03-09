"""Booking Model — Create, Cancel, History, Seat Locking"""
from datetime import datetime, timezone, timedelta
from models.db import get_db


class Booking:
    """Booking model with seat locking and status management."""

    STATUSES = ['pending', 'confirmed', 'cancelled', 'completed', 'waitlisted']

    @staticmethod
    def create(user_id, travel_id, data):
        """Create a new booking."""
        db = get_db()
        booking = {
            'user_id': str(user_id),
            'travel_id': str(travel_id),
            'booking_reference': data.get('booking_reference', Booking._generate_booking_reference()),
            'travel_type': data.get('travel_type', ''),
            'travel_name': data.get('travel_name', ''),
            'source': data.get('source', ''),
            'destination': data.get('destination', ''),
            'travel_date': data.get('travel_date', ''),
            'passengers': data.get('passengers', 1),
            'seat_numbers': data.get('seat_numbers', []),
            'class_type': data.get('class_type', ''),
            'room_type': data.get('room_type', ''),
            'boarding_point': data.get('boarding_point', ''),
            'status': data.get('status', 'pending'),
            'payment_status': 'pending',
            'invoice_path': '',
            'invoice_sent': False,
            'ticket_path': '',
            'ticket_sent': False,
            'amount': data.get('amount', 0),
            'coupon_code': data.get('coupon_code', ''),
            'discount': data.get('discount', 0),
            'pnr': data.get('pnr', Booking._generate_pnr()),
            'booking_date': datetime.now(timezone.utc),
            'updated_at': datetime.now(timezone.utc),
            'history': [{
                'event': 'booking_created',
                'status': data.get('status', 'pending'),
                'timestamp': datetime.now(timezone.utc)
            }]
        }
        return db.insert('bookings', booking)

    @staticmethod
    def _generate_pnr():
        """Generate a random PNR number."""
        import random
        import string
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

    @staticmethod
    def _generate_booking_reference():
        """Generate human-readable booking reference."""
        import random
        import string
        return 'BK' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

    @staticmethod
    def find_by_id(booking_id):
        """Find booking by ID."""
        db = get_db()
        return db.find_one('bookings', {'_id': str(booking_id)})

    @staticmethod
    def find_by_pnr(pnr):
        """Find booking by PNR code."""
        db = get_db()
        return db.find_one('bookings', {'pnr': (pnr or '').upper()})

    @staticmethod
    def update_status(booking_id, status, payment_status=None):
        """Update booking and payment status."""
        db = get_db()
        now = datetime.now(timezone.utc)
        update = {'status': status, 'updated_at': now}
        if payment_status:
            update['payment_status'] = payment_status
        db.update_first(
            'bookings',
            {'_id': str(booking_id)},
            set_values=update,
            push_values={
                'history': {
                    '$each': [{
                        'event': 'status_updated',
                        'status': status,
                        'payment_status': payment_status or 'unchanged',
                        'timestamp': now
                    }]
                }
            },
        )

    @staticmethod
    def update_invoice_details(booking_id, invoice_path, invoice_sent, ticket_path='', ticket_sent=False):
        """Update invoice and ticket metadata for a booking."""
        db = get_db()
        now = datetime.now(timezone.utc)
        db.update_first(
            'bookings',
            {'_id': str(booking_id)},
            set_values={
                'invoice_path': invoice_path,
                'invoice_sent': bool(invoice_sent),
                'ticket_path': ticket_path,
                'ticket_sent': bool(ticket_sent),
                'updated_at': now,
            },
            push_values={
                'history': {
                    '$each': [{
                        'event': 'invoice_updated',
                        'invoice_path': invoice_path,
                        'invoice_sent': bool(invoice_sent),
                        'ticket_path': ticket_path,
                        'ticket_sent': bool(ticket_sent),
                        'timestamp': now,
                    }]
                }
            },
        )

    @staticmethod
    def get_user_bookings(user_id, page=1, per_page=10):
        """Get paginated bookings for a user."""
        db = get_db()
        skip = (page - 1) * per_page
        bookings = db.find_many(
            'bookings',
            {'user_id': str(user_id)},
            sort_by='booking_date',
            sort_order=-1,
            skip=skip,
            limit=per_page,
        )
        total = db.count('bookings', {'user_id': str(user_id)})
        return bookings, total

    @staticmethod
    def cancel(booking_id):
        """Cancel a booking."""
        db = get_db()
        booking = db.find_one('bookings', {'_id': str(booking_id)})
        if booking and booking['status'] not in ['cancelled', 'completed']:
            db.update_first(
                'bookings',
                {'_id': str(booking_id)},
                set_values={
                    'status': 'cancelled',
                    'payment_status': 'refund_initiated',
                    'updated_at': datetime.now(timezone.utc),
                },
            )
            return True
        return False

    @staticmethod
    def lock_seat(user_id, travel_id, seat_numbers):
        """Lock seats for 5 minutes during booking process."""
        db = get_db()
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(minutes=5)

        Booking.cleanup_expired_locks()
        Booking.release_locks(user_id, travel_id)

        # Validate no active locks owned by other users for requested seats.
        existing = db.find_many(
            'seat_locks',
            {
                'travel_id': str(travel_id),
                'seat_number': {'$in': seat_numbers},
                'expires_at': {'$gt': now},
                'user_id': {'$ne': str(user_id)},
            },
        )
        if existing:
            return {'success': False, 'error': 'One or more seats are already locked'}

        for seat in seat_numbers:
            db.update_first(
                'seat_locks',
                {'travel_id': str(travel_id), 'seat_number': seat},
                set_values={
                    'user_id': str(user_id),
                    'travel_id': str(travel_id),
                    'seat_number': seat,
                    'expires_at': expires_at,
                    'updated_at': now,
                },
                set_on_insert={'created_at': now},
                upsert=True,
            )

        return {'success': True, 'expires_at': expires_at}

    @staticmethod
    def get_locked_seats(travel_id):
        """Get all currently locked seats for a listing."""
        db = get_db()
        Booking.cleanup_expired_locks()
        locks = db.find_many(
            'seat_locks',
            {'travel_id': str(travel_id), 'expires_at': {'$gt': datetime.now(timezone.utc)}},
        )
        return [lock.get('seat_number') for lock in locks if lock.get('seat_number')]

    @staticmethod
    def cleanup_expired_locks():
        """Delete expired seat locks immediately."""
        db = get_db()
        db.delete_many('seat_locks', {'expires_at': {'$lte': datetime.now(timezone.utc)}})

    @staticmethod
    def has_confirmed_seat_conflicts(travel_id, seat_numbers):
        """Check whether seats are already booked."""
        db = get_db()
        if not seat_numbers:
            return []
        conflicts = db.find_many(
            'bookings',
            {
                'travel_id': str(travel_id),
                'status': {'$in': ['confirmed', 'completed']},
                'seat_numbers': {'$in': seat_numbers},
            },
        )
        conflict_set = set()
        for row in conflicts:
            for seat in row.get('seat_numbers', []):
                if seat in seat_numbers:
                    conflict_set.add(seat)
        return sorted(conflict_set)

    @staticmethod
    def has_active_lock_conflicts(user_id, travel_id, seat_numbers):
        """Check if active seat locks exist for other users."""
        db = get_db()
        if not seat_numbers:
            return []
        Booking.cleanup_expired_locks()
        locks = db.find_many(
            'seat_locks',
            {
                'travel_id': str(travel_id),
                'seat_number': {'$in': seat_numbers},
                'expires_at': {'$gt': datetime.now(timezone.utc)},
                'user_id': {'$ne': str(user_id)},
            },
        )
        return sorted({row.get('seat_number') for row in locks if row.get('seat_number')})

    @staticmethod
    def verify_user_locks(user_id, travel_id, seat_numbers):
        """Verify all selected seats are actively locked by current user."""
        db = get_db()
        if not seat_numbers:
            return True
        Booking.cleanup_expired_locks()
        count = db.count(
            'seat_locks',
            {
                'user_id': str(user_id),
                'travel_id': str(travel_id),
                'seat_number': {'$in': seat_numbers},
                'expires_at': {'$gt': datetime.now(timezone.utc)},
            },
        )
        return count == len(set(seat_numbers))

    @staticmethod
    def release_locks(user_id, travel_id):
        """Release seat locks for a user."""
        db = get_db()
        db.delete_many('seat_locks', {'user_id': str(user_id), 'travel_id': str(travel_id)})

    @staticmethod
    def get_all_bookings(page=1, per_page=20, status=None):
        """Get all bookings with pagination (admin)."""
        db = get_db()
        query = {}
        if status:
            query['status'] = status
        skip = (page - 1) * per_page
        bookings = db.find_many('bookings', query, sort_by='booking_date', sort_order=-1, skip=skip, limit=per_page)
        total = db.count('bookings', query)
        return bookings, total

    @staticmethod
    def count(query=None):
        """Count bookings."""
        db = get_db()
        return db.count('bookings', query or {})

    @staticmethod
    def get_revenue():
        """Get total revenue from completed bookings."""
        db = get_db()
        paid = db.find_many('bookings', {'payment_status': 'paid'})
        return round(sum(float(b.get('amount', 0) or 0) for b in paid), 2)

    @staticmethod
    def get_revenue_by_month():
        """Get revenue grouped by month for charts."""
        db = get_db()
        paid = db.find_many('bookings', {'payment_status': 'paid'})
        grouped = {}
        for row in paid:
            booking_date = row.get('booking_date')
            if not isinstance(booking_date, datetime):
                continue
            key = (booking_date.year, booking_date.month)
            bucket = grouped.setdefault(key, {'total': 0.0, 'count': 0})
            bucket['total'] += float(row.get('amount', 0) or 0)
            bucket['count'] += 1

        output = []
        for (year, month), data in sorted(grouped.items()):
            output.append({
                '_id': {'year': year, 'month': month},
                'total': round(data['total'], 2),
                'count': data['count'],
            })
        return output[:12]
