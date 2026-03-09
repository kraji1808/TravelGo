"""Booking Routes — Flight, Hotel, Train, Bus Booking (Session-based)"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, session
from models.booking import Booking
from models.listing import Listing
from models.transaction import Transaction
from models.extras import Coupon
from utils.ticket import generate_ticket_pdf
from utils.validators import parse_positive_int, sanitize_text
import io

booking_bp = Blueprint('booking', __name__, url_prefix='/booking')


def login_required(f):
    """Decorator for routes that require login."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please login to continue.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@booking_bp.route('/detail/<listing_id>')
def detail(listing_id):
    listing = Listing.find_by_id(listing_id)
    if not listing:
        flash('Listing not found.', 'error')
        return redirect(url_for('search.search_page'))

    locked_seats = Booking.get_locked_seats(listing_id)
    listing['_id'] = str(listing['_id'])

    template_map = {
        'flight': 'booking/flight.html',
        'hotel': 'booking/hotel.html',
        'train': 'booking/train.html',
        'bus': 'booking/bus.html'
    }
    template = template_map.get(listing['type'], 'booking/flight.html')
    return render_template(template, listing=listing, locked_seats=locked_seats)


@booking_bp.route('/lock-seat', methods=['POST'])
@login_required
def lock_seat():
    user_id = session['user_id']
    data = request.get_json() or {}
    travel_id = sanitize_text(data.get('travel_id'), 80)
    seat_numbers = [sanitize_text(s, 12) for s in data.get('seat_numbers', []) if sanitize_text(s, 12)]

    if not travel_id or not seat_numbers:
        return jsonify({'error': 'Missing required fields'}), 400

    lock_conflicts = Booking.has_active_lock_conflicts(user_id, travel_id, seat_numbers)
    booking_conflicts = Booking.has_confirmed_seat_conflicts(travel_id, seat_numbers)
    conflicts = sorted(set(lock_conflicts + booking_conflicts))
    if conflicts:
        return jsonify({'error': f'Seats {conflicts} are already locked'}), 409

    lock_result = Booking.lock_seat(user_id, travel_id, seat_numbers)
    if not lock_result.get('success'):
        return jsonify({'error': lock_result.get('error', 'Unable to lock selected seats')}), 409

    return jsonify({'success': True, 'message': 'Seats locked for 5 minutes'})


@booking_bp.route('/create', methods=['POST'])
@login_required
def create_booking():
    user_id = session['user_id']
    travel_id = sanitize_text(request.form.get('travel_id'), 80)
    listing = Listing.find_by_id(travel_id)
    if not listing:
        flash('Travel listing not found.', 'error')
        return redirect(url_for('search.search_page'))

    passengers = parse_positive_int(request.form.get('passengers'), default=1, minimum=1, maximum=12)
    if listing['available_seats'] < passengers:
        flash('Not enough seats available.', 'error')
        return redirect(url_for('booking.detail', listing_id=travel_id))

    amount = listing['dynamic_price'] * passengers
    discount = 0
    coupon_code = sanitize_text(request.form.get('coupon_code', ''), 32)

    if coupon_code:
        disc, err = Coupon.validate(coupon_code, amount)
        if disc:
            discount = disc
            amount -= discount
        else:
            flash(err, 'warning')

    seat_numbers = request.form.getlist('seat_numbers')
    if not seat_numbers and listing['type'] in ['flight', 'bus']:
        seat_numbers = request.form.get('seat_numbers_str', '').split(',')
    seat_numbers = [sanitize_text(s, 12) for s in seat_numbers if sanitize_text(s, 12)]

    if listing['type'] in ['flight', 'bus']:
        if len(seat_numbers) != passengers:
            flash('Please select seats equal to passenger count.', 'error')
            return redirect(url_for('booking.detail', listing_id=travel_id))
        if not Booking.verify_user_locks(user_id, travel_id, seat_numbers):
            lock_conflicts = Booking.has_active_lock_conflicts(user_id, travel_id, seat_numbers)
            booked_conflicts = Booking.has_confirmed_seat_conflicts(travel_id, seat_numbers)
            conflicts = sorted(set(lock_conflicts + booked_conflicts))
            if conflicts:
                flash(f'Seats are no longer available: {", ".join(conflicts)}', 'error')
                return redirect(url_for('booking.detail', listing_id=travel_id))

            lock_result = Booking.lock_seat(user_id, travel_id, seat_numbers)
            if not lock_result.get('success'):
                flash('Seat lock expired or invalid. Please select seats again.', 'error')
                return redirect(url_for('booking.detail', listing_id=travel_id))

    conflicts = Booking.has_confirmed_seat_conflicts(travel_id, seat_numbers)
    if conflicts:
        flash(f'Seats already booked: {", ".join(conflicts)}', 'error')
        return redirect(url_for('booking.detail', listing_id=travel_id))

    booking_data = {
        'travel_type': listing['type'],
        'travel_name': listing.get('name', ''),
        'source': listing.get('source', ''),
        'destination': listing.get('destination', ''),
        'travel_date': listing.get('travel_date', ''),
        'passengers': passengers,
        'seat_numbers': seat_numbers,
        'class_type': request.form.get('class_type', ''),
        'room_type': request.form.get('room_type', ''),
        'boarding_point': request.form.get('boarding_point', ''),
        'amount': round(amount, 2),
        'coupon_code': coupon_code,
        'discount': discount,
        'status': 'pending'
    }

    booking = Booking.create(user_id, travel_id, booking_data)

    if coupon_code and discount > 0:
        Coupon.use(coupon_code)

    Booking.release_locks(user_id, travel_id)

    return redirect(url_for('payment.pay', booking_id=str(booking['_id'])))


@booking_bp.route('/history')
@login_required
def history():
    user_id = session['user_id']
    page = int(request.args.get('page', 1))
    bookings, total = Booking.get_user_bookings(user_id, page)
    pages = (total + 9) // 10

    for b in bookings:
        b['_id'] = str(b['_id'])
        b['user_id'] = str(b['user_id'])
        b['travel_id'] = str(b['travel_id'])

    return render_template('booking/history.html', bookings=bookings, page=page, pages=pages, total=total)


@booking_bp.route('/cancel/<booking_id>', methods=['POST'])
@login_required
def cancel(booking_id):
    user_id = session['user_id']
    booking = Booking.find_by_id(booking_id)

    if not booking:
        flash('Booking not found.', 'error')
        return redirect(url_for('booking.history'))

    if str(booking['user_id']) != user_id:
        flash('Unauthorized.', 'error')
        return redirect(url_for('booking.history'))

    if Booking.cancel(booking_id):
        Listing.increment_seats(str(booking['travel_id']), booking.get('passengers', 1))
        refund_amount = booking['amount'] * 0.85
        Transaction.create_refund(booking_id, round(refund_amount, 2))
        flash(f'Booking cancelled. Refund of ₹{round(refund_amount, 2)} initiated (15% cancellation charge).', 'success')
    else:
        flash('Unable to cancel this booking.', 'error')

    return redirect(url_for('booking.history'))


@booking_bp.route('/ticket/<booking_id>')
@login_required
def download_ticket(booking_id):
    user_id = session['user_id']
    booking = Booking.find_by_id(booking_id)

    if not booking or str(booking['user_id']) != user_id:
        flash('Booking not found.', 'error')
        return redirect(url_for('booking.history'))

    if booking['status'] != 'confirmed':
        flash('Ticket available only for confirmed bookings.', 'error')
        return redirect(url_for('booking.history'))

    listing = Listing.find_by_id(str(booking['travel_id']))
    pdf_buffer = generate_ticket_pdf(booking, listing)

    return send_file(
        io.BytesIO(pdf_buffer),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'TravelGo_Ticket_{booking["pnr"]}.pdf'
    )


@booking_bp.route('/pnr/<pnr>')
def check_pnr(pnr):
    booking = Booking.find_by_pnr(pnr)
    if booking:
        return jsonify({'found': True, 'booking': {
            'pnr': booking['pnr'],
            'status': booking['status'],
            'travel_name': booking.get('travel_name', ''),
            'source': booking.get('source', ''),
            'destination': booking.get('destination', ''),
            'travel_date': booking.get('travel_date', ''),
            'passengers': booking.get('passengers', 1),
            'class_type': booking.get('class_type', ''),
            'seat_numbers': booking.get('seat_numbers', [])
        }})
    return jsonify({'found': False, 'message': 'PNR not found'})
