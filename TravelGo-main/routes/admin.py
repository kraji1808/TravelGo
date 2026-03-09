"""Admin Routes — Dashboard, Inventory, User Management (Session-based)"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from functools import wraps
from models.user import User
from models.listing import Listing
from models.booking import Booking
from models.transaction import Transaction
from models.extras import Coupon
from models.db import get_db
from utils.validators import parse_positive_int, parse_non_negative_float, sanitize_text

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    """Decorator to require admin role."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('auth.login'))
        if session.get('user_role') != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/')
@admin_required
def dashboard():
    stats = {
        'total_users': User.count(),
        'total_bookings': Booking.count(),
        'total_revenue': Booking.get_revenue(),
        'total_listings': Listing.count(),
        'active_listings': Listing.count({'active': True}),
        'pending_bookings': Booking.count({'status': 'pending'}),
        'confirmed_bookings': Booking.count({'status': 'confirmed'}),
        'cancelled_bookings': Booking.count({'status': 'cancelled'}),
    }
    revenue_data = Booking.get_revenue_by_month()
    recent_bookings, _ = Booking.get_all_bookings(page=1, per_page=10)

    for b in recent_bookings:
        b['_id'] = str(b['_id'])
        b['user_id'] = str(b['user_id'])
        b['travel_id'] = str(b['travel_id'])

    return render_template('admin/dashboard.html',
                           stats=stats, revenue_data=revenue_data,
                           recent_bookings=recent_bookings)


@admin_bp.route('/listings')
@admin_required
def listings():
    page = parse_positive_int(request.args.get('page'), default=1, minimum=1, maximum=500)
    travel_type = sanitize_text(request.args.get('type', ''), 20)
    filters = {'type': travel_type} if travel_type else {}
    listing_list, total = Listing.search(filters, page, per_page=20)
    pages = (total + 19) // 20

    for l in listing_list:
        l['_id'] = str(l['_id'])

    return render_template('admin/listings.html',
                           listings=listing_list, page=page,
                           pages=pages, travel_type=travel_type)


@admin_bp.route('/listings/add', methods=['POST'])
@admin_required
def add_listing():
    data = {
        'type': sanitize_text(request.form.get('type'), 20),
        'name': sanitize_text(request.form.get('name'), 120),
        'source': sanitize_text(request.form.get('source'), 80),
        'destination': sanitize_text(request.form.get('destination'), 80),
        'base_price': parse_non_negative_float(request.form.get('base_price', 0), default=0),
        'total_seats': parse_positive_int(request.form.get('total_seats', 100), default=100, minimum=1, maximum=5000),
        'available_seats': parse_positive_int(request.form.get('total_seats', 100), default=100, minimum=1, maximum=5000),
        'departure_time': sanitize_text(request.form.get('departure_time', ''), 20),
        'arrival_time': sanitize_text(request.form.get('arrival_time', ''), 20),
        'duration': sanitize_text(request.form.get('duration', ''), 30),
        'travel_date': sanitize_text(request.form.get('travel_date', ''), 20),
        'operator': sanitize_text(request.form.get('operator', ''), 80),
        'class_type': sanitize_text(request.form.get('class_type', ''), 20),
    }
    Listing.create(data)
    flash('Listing added successfully!', 'success')
    return redirect(url_for('admin.listings'))


@admin_bp.route('/listings/edit/<listing_id>', methods=['POST'])
@admin_required
def edit_listing(listing_id):
    data = {}
    for field in ['name', 'source', 'destination', 'departure_time', 'arrival_time',
                  'duration', 'travel_date', 'operator', 'class_type']:
        val = request.form.get(field)
        if val is not None:
            data[field] = sanitize_text(val, 120)
    if request.form.get('base_price'):
        data['base_price'] = parse_non_negative_float(request.form['base_price'])
    if request.form.get('total_seats'):
        data['total_seats'] = parse_positive_int(request.form['total_seats'], default=1, minimum=1, maximum=5000)
    if request.form.get('available_seats'):
        data['available_seats'] = parse_positive_int(request.form['available_seats'], default=1, minimum=1, maximum=5000)
    if request.form.get('active') is not None:
        data['active'] = request.form.get('active') == 'true'

    Listing.update(listing_id, data)
    flash('Listing updated!', 'success')
    return redirect(url_for('admin.listings'))


@admin_bp.route('/listings/delete/<listing_id>', methods=['POST'])
@admin_required
def delete_listing(listing_id):
    Listing.update(listing_id, {'active': False})
    flash('Listing deactivated.', 'success')
    return redirect(url_for('admin.listings'))


@admin_bp.route('/listings/delete-permanent/<listing_id>', methods=['POST'])
@admin_required
def delete_listing_permanent(listing_id):
    db = get_db()
    listing = Listing.find_by_id(listing_id)
    if not listing:
        flash('Listing not found.', 'error')
        return redirect(url_for('admin.listings'))

    linked_bookings = db.count('bookings', {'travel_id': listing['_id']})
    if linked_bookings > 0:
        flash('Cannot permanently delete listing with existing bookings. Deactivate it instead.', 'error')
        return redirect(url_for('admin.listings'))

    if Listing.delete(listing_id):
        flash('Listing deleted permanently.', 'success')
    return redirect(url_for('admin.listings'))


@admin_bp.route('/users')
@admin_required
def users():
    page = parse_positive_int(request.args.get('page'), default=1, minimum=1, maximum=500)
    user_list, total = User.get_all_users(page)
    pages = (total + 19) // 20
    for u in user_list:
        u['_id'] = str(u['_id'])
    return render_template('admin/users.html', users=user_list, page=page, pages=pages)


@admin_bp.route('/users/block/<user_id>', methods=['POST'])
@admin_required
def block_user(user_id):
    action = request.form.get('action', 'block')
    User.block_user(user_id, blocked=(action == 'block'))
    flash(f'User {"blocked" if action == "block" else "unblocked"}.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/coupons', methods=['GET', 'POST'])
@admin_required
def coupons():
    if request.method == 'POST':
        code = sanitize_text(request.form.get('code', ''), 24)
        discount = parse_non_negative_float(request.form.get('discount_percent', 10), default=10, maximum=90)
        min_amount = parse_non_negative_float(request.form.get('min_amount', 0), default=0)
        max_uses = parse_positive_int(request.form.get('max_uses', 100), default=100, minimum=1, maximum=100000)
        Coupon.create(code, discount, min_amount, max_uses)
        flash('Coupon created!', 'success')

    coupon_list = Coupon.get_all()
    return render_template('admin/coupons.html', coupons=coupon_list)


@admin_bp.route('/api/stats')
@admin_required
def api_stats():
    return jsonify({
        'total_users': User.count(),
        'total_bookings': Booking.count(),
        'total_revenue': Booking.get_revenue(),
        'active_listings': Listing.count({'active': True}),
        'revenue_by_month': Booking.get_revenue_by_month()
    })
