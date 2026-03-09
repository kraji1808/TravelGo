"""Extra Models — Coupons, Wishlist, Reviews, Blog"""
from datetime import datetime, timezone
from models.db import get_db


class Coupon:
    """Coupon code management."""

    @staticmethod
    def create(code, discount_percent, min_amount=0, max_uses=100, expires_at=None):
        db = get_db()
        coupon = {
            'code': code.upper(),
            'discount_percent': discount_percent,
            'min_amount': min_amount,
            'max_uses': max_uses,
            'used_count': 0,
            'active': True,
            'expires_at': expires_at,
            'created_at': datetime.now(timezone.utc)
        }
        return db.insert('coupons', coupon)

    @staticmethod
    def validate(code, amount):
        db = get_db()
        coupon = db.find_one(
            'coupons',
            {
                'code': code.upper(),
                'active': True,
                '$expr': {'$lt': ['$used_count', '$max_uses']}
            }
        )
        if not coupon:
            return None, 'Invalid or expired coupon'
        if amount < coupon.get('min_amount', 0):
            return None, f'Minimum order amount is ₹{coupon["min_amount"]}'
        if coupon.get('expires_at') and coupon['expires_at'] < datetime.now(timezone.utc):
            return None, 'Coupon has expired'
        discount = round(amount * coupon['discount_percent'] / 100, 2)
        return discount, None

    @staticmethod
    def use(code):
        db = get_db()
        db.update_first('coupons', {'code': code.upper()}, inc_values={'used_count': 1})

    @staticmethod
    def get_all():
        db = get_db()
        return db.find_many('coupons', sort_by='created_at', sort_order=-1)


class Wishlist:
    """User wishlist management."""

    @staticmethod
    def add(user_id, travel_id):
        db = get_db()
        try:
            db.insert('wishlists', {
                'user_id': str(user_id),
                'travel_id': str(travel_id),
                'created_at': datetime.now(timezone.utc)
            })
            return True
        except Exception:
            return False

    @staticmethod
    def remove(user_id, travel_id):
        db = get_db()
        db.delete_first('wishlists', {'user_id': str(user_id), 'travel_id': str(travel_id)})

    @staticmethod
    def get_user_wishlist(user_id):
        db = get_db()
        wishes = db.find_many('wishlists', {'user_id': str(user_id)}, sort_by='created_at', sort_order=-1)
        # Populate listing details
        listing_ids = [w['travel_id'] for w in wishes]
        listings = {l['_id']: l for l in db.find_many('travel_listings', {'_id': {'$in': listing_ids}})}
        for w in wishes:
            w['listing'] = listings.get(w['travel_id'], {})
        return wishes

    @staticmethod
    def is_wishlisted(user_id, travel_id):
        db = get_db()
        return db.find_one('wishlists', {'user_id': str(user_id), 'travel_id': str(travel_id)}) is not None


class Review:
    """Review and rating system."""

    @staticmethod
    def create(user_id, travel_id, rating, comment, user_name=''):
        db = get_db()
        review = {
            'user_id': str(user_id),
            'travel_id': str(travel_id),
            'rating': min(5, max(1, int(rating))),
            'comment': comment,
            'user_name': user_name,
            'created_at': datetime.now(timezone.utc)
        }
        db.update_first(
            'reviews',
            {'user_id': str(user_id), 'travel_id': str(travel_id)},
            set_values=review,
            upsert=True,
            set_on_insert={'created_at': datetime.now(timezone.utc)}
        )
        # Update listing average rating.
        review_rows = db.find_many('reviews', {'travel_id': str(travel_id)})
        if review_rows:
            total = sum(float(r.get('rating', 0) or 0) for r in review_rows)
            count = len(review_rows)
            db.update_first(
                'travel_listings',
                {'_id': str(travel_id)},
                set_values={'ratings': round(total / count, 1), 'rating_count': count},
            )
        return review

    @staticmethod
    def get_listing_reviews(travel_id, page=1, per_page=10):
        db = get_db()
        skip = (page - 1) * per_page
        reviews = db.find_many(
            'reviews',
            {'travel_id': str(travel_id)},
            sort_by='created_at',
            sort_order=-1,
            skip=skip,
            limit=per_page,
        )
        total = db.count('reviews', {'travel_id': str(travel_id)})
        return reviews, total


class Blog:
    """Travel blog posts."""

    @staticmethod
    def create(title, content, author, image='', tags=None):
        db = get_db()
        post = {
            'title': title,
            'content': content,
            'author': author,
            'image': image,
            'tags': tags or [],
            'views': 0,
            'created_at': datetime.now(timezone.utc)
        }
        return db.insert('blogs', post)

    @staticmethod
    def get_all(page=1, per_page=9):
        db = get_db()
        skip = (page - 1) * per_page
        posts = db.find_many('blogs', sort_by='created_at', sort_order=-1, skip=skip, limit=per_page)
        total = db.count('blogs', {})
        return posts, total

    @staticmethod
    def find_by_id(blog_id):
        db = get_db()
        db.update_first('blogs', {'_id': str(blog_id)}, inc_values={'views': 1})
        return db.find_one('blogs', {'_id': str(blog_id)})


class PriceAlert:
    """Price drop alert simulation and subscription management."""

    @staticmethod
    def upsert(user_id, travel_id, target_price):
        db = get_db()
        now = datetime.now(timezone.utc)
        db.update_first(
            'price_alerts',
            {'user_id': str(user_id), 'travel_id': str(travel_id)},
            set_values={
                'target_price': float(target_price),
                'active': True,
                'updated_at': now,
            },
            set_on_insert={'created_at': now},
            upsert=True,
        )

    @staticmethod
    def list_user_alerts(user_id):
        db = get_db()
        alerts = db.find_many('price_alerts', {'user_id': str(user_id), 'active': True}, sort_by='updated_at', sort_order=-1)
        listing_ids = [a['travel_id'] for a in alerts]
        listings = {l['_id']: l for l in db.find_many('travel_listings', {'_id': {'$in': listing_ids}})}
        for alert in alerts:
            listing = listings.get(alert['travel_id'])
            if listing:
                alert['listing'] = listing
                current_price = float(listing.get('dynamic_price', listing.get('base_price', 0)))
                target_price = float(alert.get('target_price', 0))
                alert['price_dropped'] = current_price <= target_price
                alert['drop_delta'] = round(max(0, target_price - current_price), 2)
            else:
                alert['listing'] = {}
                alert['price_dropped'] = False
                alert['drop_delta'] = 0
        return alerts

    @staticmethod
    def deactivate(user_id, travel_id):
        db = get_db()
        db.update_first(
            'price_alerts',
            {'user_id': str(user_id), 'travel_id': str(travel_id)},
            set_values={'active': False, 'updated_at': datetime.now(timezone.utc)}
        )
