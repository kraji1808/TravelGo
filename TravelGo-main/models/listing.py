"""Travel Listing Model — Dynamic Pricing Engine"""
import random
from datetime import datetime, timezone, timedelta
from models.db import get_db


class Listing:
    """Travel listing model with dynamic pricing simulation."""

    TYPES = ['flight', 'hotel', 'train', 'bus']

    @staticmethod
    def create(data):
        """Create a new travel listing."""
        db = get_db()
        listing = {
            'type': data['type'],
            'name': data.get('name', ''),
            'source': data.get('source', ''),
            'destination': data.get('destination', ''),
            'departure_time': data.get('departure_time', ''),
            'arrival_time': data.get('arrival_time', ''),
            'duration': data.get('duration', ''),
            'travel_date': data.get('travel_date', ''),
            'total_seats': data.get('total_seats', 100),
            'available_seats': data.get('available_seats', 100),
            'base_price': data.get('base_price', 0),
            'dynamic_price': data.get('base_price', 0),
            'ratings': data.get('ratings', round(random.uniform(3.0, 5.0), 1)),
            'rating_count': data.get('rating_count', random.randint(10, 500)),
            'amenities': data.get('amenities', []),
            'images': data.get('images', []),
            'operator': data.get('operator', ''),
            'class_type': data.get('class_type', ''),
            # Hotel specific
            'room_types': data.get('room_types', []),
            'address': data.get('address', ''),
            'cancellation_policy': data.get('cancellation_policy', 'Free cancellation up to 24 hours before check-in'),
            # Train specific
            'train_number': data.get('train_number', ''),
            'seat_classes': data.get('seat_classes', []),
            # Bus specific
            'bus_type': data.get('bus_type', ''),
            'boarding_points': data.get('boarding_points', []),
            'dropping_points': data.get('dropping_points', []),
            'seat_layout': data.get('seat_layout', ''),

            'active': True,
            'created_at': datetime.now(timezone.utc)
        }
        return db.insert('travel_listings', listing)

    @staticmethod
    def calculate_dynamic_price(listing):
        """Calculate dynamic price based on multiple factors."""
        base = listing.get('base_price', 0)
        available = listing.get('available_seats', 100)
        travel_date_str = listing.get('travel_date', '')

        multiplier = 1.0

        # Factor 1: Seat scarcity
        if available < 10:
            multiplier += 0.10

        # Factor 2: Date proximity
        if travel_date_str:
            try:
                travel_date = datetime.strptime(travel_date_str, '%Y-%m-%d')
                days_until = (travel_date.date() - datetime.now().date()).days
                if 0 <= days_until <= 3:
                    multiplier += 0.12
            except (ValueError, TypeError):
                pass

        # Factor 3: Weekend surge (Fri, Sat, Sun)
        if datetime.now().weekday() >= 5:  # Saturday=5, Sunday=6
            multiplier += 0.08

        # Factor 4: Small random fluctuation (±2%)
        multiplier += random.uniform(-0.02, 0.02)

        dynamic_price = round(base * multiplier, 2)
        return max(dynamic_price, 0)

    @staticmethod
    def search(filters, page=1, per_page=12, sort_by='dynamic_price', sort_order=1):
        """Search listings with filters, sorting, and pagination."""
        db = get_db()
        query = {'active': True}

        if filters.get('type'):
            query['type'] = filters['type']
        if filters.get('source'):
            query['source'] = {'$regex': filters['source'], '$options': 'i'}
        if filters.get('destination'):
            query['destination'] = {'$regex': filters['destination'], '$options': 'i'}
        if filters.get('travel_date'):
            query['travel_date'] = filters['travel_date']
        if filters.get('min_price'):
            query['dynamic_price'] = {'$gte': float(filters['min_price'])}
        if filters.get('max_price'):
            query.setdefault('dynamic_price', {})['$lte'] = float(filters['max_price'])
        if filters.get('class_type'):
            query['class_type'] = filters['class_type']

        skip = (page - 1) * per_page
        sort_field = sort_by if sort_by in ['dynamic_price', 'ratings', 'departure_time', 'duration'] else 'dynamic_price'
        listings = db.find_many(
            'travel_listings',
            filters=query,
            sort_by=sort_field,
            sort_order=sort_order,
            skip=skip,
            limit=per_page,
        )

        # Update dynamic prices
        for listing in listings:
            new_price = Listing.calculate_dynamic_price(listing)
            if new_price != listing.get('dynamic_price'):
                db.update_first('travel_listings', {'_id': listing['_id']}, set_values={'dynamic_price': new_price})
                listing['dynamic_price'] = new_price

        total = db.count('travel_listings', query)
        return listings, total

    @staticmethod
    def find_by_id(listing_id):
        """Find listing by ID."""
        db = get_db()
        listing = db.find_one('travel_listings', {'_id': str(listing_id)})
        if listing:
            new_price = Listing.calculate_dynamic_price(listing)
            if new_price != listing.get('dynamic_price'):
                db.update_first('travel_listings', {'_id': str(listing_id)}, set_values={'dynamic_price': new_price})
                listing['dynamic_price'] = new_price
        return listing

    @staticmethod
    def update(listing_id, data):
        """Update a listing (admin)."""
        db = get_db()
        allowed = {'name', 'source', 'destination', 'base_price', 'total_seats',
                    'available_seats', 'departure_time', 'arrival_time', 'duration',
                    'travel_date', 'amenities', 'operator', 'active', 'class_type',
                    'room_types', 'seat_classes', 'bus_type', 'boarding_points',
                    'dropping_points', 'images', 'address', 'cancellation_policy'}
        update = {k: v for k, v in data.items() if k in allowed}
        if 'base_price' in update:
            update['dynamic_price'] = update['base_price']
        db.update_first('travel_listings', {'_id': str(listing_id)}, set_values=update)
        return Listing.find_by_id(listing_id)

    @staticmethod
    def decrement_seats(listing_id, count=1):
        """Decrease available seats after booking."""
        db = get_db()
        listing = db.find_one('travel_listings', {'_id': str(listing_id)})
        if not listing:
            return
        if int(listing.get('available_seats', 0)) < int(count):
            return
        db.update_first('travel_listings', {'_id': str(listing_id)}, inc_values={'available_seats': -count})

    @staticmethod
    def increment_seats(listing_id, count=1):
        """Increase available seats after cancellation."""
        db = get_db()
        db.update_first('travel_listings', {'_id': str(listing_id)}, inc_values={'available_seats': count})

    @staticmethod
    def get_popular_destinations(limit=8):
        """Get most popular destinations based on bookings."""
        db = get_db()
        listings = db.find_many('travel_listings', filters={'active': True})
        grouped = {}
        for listing in listings:
            dest = listing.get('destination', '')
            if not dest:
                continue
            row = grouped.setdefault(dest, {
                '_id': dest,
                'rating_total': 0.0,
                'rating_count': 0,
                'min_price': float('inf'),
                'count': 0,
                'type': listing.get('type', ''),
            })
            row['rating_total'] += float(listing.get('ratings', 0) or 0)
            row['rating_count'] += 1
            row['min_price'] = min(row['min_price'], float(listing.get('dynamic_price', 0) or 0))
            row['count'] += 1

        results = []
        for _, value in grouped.items():
            avg_rating = value['rating_total'] / value['rating_count'] if value['rating_count'] else 0
            results.append({
                '_id': value['_id'],
                'avg_rating': round(avg_rating, 2),
                'min_price': 0 if value['min_price'] == float('inf') else round(value['min_price'], 2),
                'count': value['count'],
                'type': value['type'],
            })

        results.sort(key=lambda x: x.get('count', 0), reverse=True)
        return results[:limit]

    @staticmethod
    def count(query=None):
        """Count listings."""
        db = get_db()
        return db.count('travel_listings', query or {})

    @staticmethod
    def delete(listing_id):
        """Permanently delete a listing."""
        db = get_db()
        return db.delete_first('travel_listings', {'_id': str(listing_id)})
