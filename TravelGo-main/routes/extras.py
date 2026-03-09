"""Recommendation & Extras Routes (Session-based)"""
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash, session
from models.listing import Listing
from models.user import User
from models.extras import Wishlist, Review, Blog, Coupon, PriceAlert
from models.db import get_db
from utils.validators import parse_positive_int, parse_non_negative_float, sanitize_text
from utils.analytics import build_trip_analytics

extras_bp = Blueprint('extras', __name__)

# Currency conversion rates (base: INR)
CURRENCY_RATES = {
    'INR': 1, 'USD': 0.012, 'EUR': 0.011, 'GBP': 0.0095,
    'AUD': 0.018, 'CAD': 0.016, 'JPY': 1.78, 'SGD': 0.016,
    'AED': 0.044, 'THB': 0.42
}


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please login to continue.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@extras_bp.route('/recommendations')
def recommendations():
    suggestions = {'history_based': [], 'budget_based': [], 'popular': []}
    suggestions['popular'] = Listing.get_popular_destinations(8)
    for p in suggestions['popular']:
        p['_id'] = str(p['_id']) if p.get('_id') else ''

    user_id = session.get('user_id')
    if user_id:
        user = User.find_by_id(user_id)
        history = user.get('search_history', []) if user else []
        if history:
            recent_dests = list(set(h.get('destination', '') for h in history[-10:] if h.get('destination')))
            for dest in recent_dests[:4]:
                listings, _ = Listing.search({'destination': dest}, page=1, per_page=3)
                for l in listings:
                    l['_id'] = str(l['_id'])
                    if l.get('created_at'):
                        l['created_at'] = l['created_at'].isoformat()
                suggestions['history_based'].extend(listings)

        budget_listings, _ = Listing.search({}, page=1, per_page=8, sort_by='dynamic_price', sort_order=1)
        for l in budget_listings:
            l['_id'] = str(l['_id'])
            if l.get('created_at'):
                l['created_at'] = l['created_at'].isoformat()
        suggestions['budget_based'] = budget_listings

    analytics = {}
    if user_id:
        db = get_db()
        bookings = db.find_many(
            'bookings',
            {'user_id': str(user_id), 'payment_status': 'paid'},
            sort_by='booking_date',
            sort_order=-1,
            limit=100,
        )
        analytics = build_trip_analytics(bookings)

    alerts = []
    if user_id:
        alerts = PriceAlert.list_user_alerts(user_id)
        for a in alerts:
            a['_id'] = str(a.get('_id', ''))
            a['user_id'] = str(a.get('user_id', ''))
            a['travel_id'] = str(a.get('travel_id', ''))
            if a.get('listing'):
                a['listing']['_id'] = str(a['listing'].get('_id', ''))

    return render_template('extras/recommendations.html', suggestions=suggestions, analytics=analytics, alerts=alerts)


@extras_bp.route('/wishlist')
@login_required
def wishlist():
    user_id = session['user_id']
    wishes = Wishlist.get_user_wishlist(user_id)
    for w in wishes:
        w['_id'] = str(w['_id'])
        w['user_id'] = str(w['user_id'])
        w['travel_id'] = str(w['travel_id'])
        if w.get('listing'):
            w['listing']['_id'] = str(w['listing'].get('_id', ''))
    return render_template('extras/wishlist.html', wishes=wishes)


@extras_bp.route('/wishlist/toggle', methods=['POST'])
@login_required
def toggle_wishlist():
    user_id = session['user_id']
    travel_id = request.form.get('travel_id') or request.json.get('travel_id')
    if Wishlist.is_wishlisted(user_id, travel_id):
        Wishlist.remove(user_id, travel_id)
        return jsonify({'wishlisted': False, 'message': 'Removed from wishlist'})
    else:
        Wishlist.add(user_id, travel_id)
        return jsonify({'wishlisted': True, 'message': 'Added to wishlist'})


@extras_bp.route('/review', methods=['POST'])
@login_required
def add_review():
    user_id = session['user_id']
    user_name = session.get('user_name', 'User')
    travel_id = request.form.get('travel_id')
    rating = parse_positive_int(request.form.get('rating', 5), default=5, minimum=1, maximum=5)
    comment = sanitize_text(request.form.get('comment', ''), 500)
    Review.create(user_id, travel_id, rating, comment, user_name)
    flash('Review submitted!', 'success')
    return redirect(request.referrer or url_for('search.search_page'))


@extras_bp.route('/reviews/<travel_id>')
def listing_reviews(travel_id):
    page = parse_positive_int(request.args.get('page'), default=1, minimum=1, maximum=1000)
    reviews, total = Review.get_listing_reviews(travel_id, page)
    for r in reviews:
        r['_id'] = str(r['_id'])
        r['user_id'] = str(r['user_id'])
        r['travel_id'] = str(r['travel_id'])
    return jsonify({'reviews': reviews, 'total': total})


@extras_bp.route('/convert-currency')
def convert_currency():
    amount = float(request.args.get('amount', 0))
    from_cur = request.args.get('from', 'INR').upper()
    to_cur = request.args.get('to', 'USD').upper()
    if from_cur not in CURRENCY_RATES or to_cur not in CURRENCY_RATES:
        return jsonify({'error': 'Unsupported currency'}), 400
    inr_amount = amount / CURRENCY_RATES.get(from_cur, 1)
    converted = round(inr_amount * CURRENCY_RATES.get(to_cur, 1), 2)
    return jsonify({
        'original': amount, 'from': from_cur, 'to': to_cur,
        'converted': converted,
        'rate': round(CURRENCY_RATES[to_cur] / CURRENCY_RATES[from_cur], 6)
    })


@extras_bp.route('/validate-coupon', methods=['POST'])
@login_required
def validate_coupon():
    payload = request.json or {}
    code = sanitize_text(payload.get('code', ''), 32)
    amount = parse_non_negative_float(payload.get('amount', 0), default=0)
    discount, error = Coupon.validate(code, amount)
    if discount:
        return jsonify({'valid': True, 'discount': discount})
    return jsonify({'valid': False, 'message': error})


@extras_bp.route('/blog')
def blog_list():
    page = parse_positive_int(request.args.get('page'), default=1, minimum=1, maximum=1000)
    posts, total = Blog.get_all(page)
    pages = (total + 8) // 9
    for p in posts:
        p['_id'] = str(p['_id'])
    return render_template('extras/blog.html', posts=posts, page=page, pages=pages)


@extras_bp.route('/blog/<blog_id>')
def blog_detail(blog_id):
    post = Blog.find_by_id(blog_id)
    if not post:
        flash('Blog post not found.', 'error')
        return redirect(url_for('extras.blog_list'))
    post['_id'] = str(post['_id'])
    return render_template('extras/blog_detail.html', post=post)


@extras_bp.route('/price-alerts')
@login_required
def price_alerts():
    user_id = session['user_id']
    alerts = PriceAlert.list_user_alerts(user_id)
    for a in alerts:
        a['_id'] = str(a.get('_id', ''))
        a['user_id'] = str(a.get('user_id', ''))
        a['travel_id'] = str(a.get('travel_id', ''))
        if a.get('listing'):
            a['listing']['_id'] = str(a['listing'].get('_id', ''))
    return jsonify({'alerts': alerts, 'count': len(alerts)})


@extras_bp.route('/price-alert', methods=['POST'])
@login_required
def create_price_alert():
    payload = request.get_json() if request.is_json else request.form
    travel_id = sanitize_text(payload.get('travel_id', ''), 80)
    target_price = parse_non_negative_float(payload.get('target_price', 0), default=0)
    if not travel_id or target_price <= 0:
        return jsonify({'success': False, 'message': 'travel_id and target_price are required'}), 400

    listing = Listing.find_by_id(travel_id)
    if not listing:
        return jsonify({'success': False, 'message': 'Listing not found'}), 404

    PriceAlert.upsert(session['user_id'], travel_id, target_price)
    return jsonify({'success': True, 'message': 'Price drop alert created'})
