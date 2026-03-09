"""Payment routes with OTP verification and invoice delivery."""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session, current_app
from models.booking import Booking
from models.listing import Listing
from models.transaction import Transaction
from models.user import User
from models.payment_otp import PaymentOTP
from services.email_service import send_payment_otp_email, send_invoice_email
from services.pdf_service import generate_invoice_pdf, generate_ticket_file
from utils.validators import sanitize_text
import qrcode
import io
import base64

payment_bp = Blueprint('payment', __name__)


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@payment_bp.route('/payment/pay/<booking_id>')
@login_required
def pay(booking_id):
    user_id = session['user_id']
    booking = Booking.find_by_id(booking_id)

    if not booking or str(booking['user_id']) != user_id:
        flash('Booking not found.', 'error')
        return redirect(url_for('booking.history'))

    if booking['payment_status'] == 'paid':
        flash('This booking is already paid.', 'info')
        return redirect(url_for('booking.history'))

    booking['_id'] = str(booking['_id'])
    qr_data_uri = _generate_qr_data_uri(booking)
    return render_template('booking/payment.html', booking=booking, qr_data_uri=qr_data_uri)


@payment_bp.route('/send-otp', methods=['POST'])
@payment_bp.route('/payment/process', methods=['POST'])
@login_required
def send_otp():
    user_id = session['user_id']
    booking_id = sanitize_text(request.form.get('booking_id'), 80)
    is_resend = request.form.get('resend', '').strip().lower() in {'1', 'true', 'yes'}
    payment_method = _normalize_payment_method(request.form.get('payment_method', 'card'))
    card_number = request.form.get('card_number', '').replace(' ', '').strip()
    cvv = request.form.get('cvv', '').strip()
    upi_id = request.form.get('upi_id', '').strip()
    bank_name = sanitize_text(request.form.get('bank_name', ''), 80)
    account_holder = sanitize_text(request.form.get('account_holder', ''), 120)
    qr_reference = sanitize_text(request.form.get('qr_reference', ''), 60)

    try:
        if not booking_id:
            return jsonify({'success': False, 'message': 'Booking ID is required.'})

        booking = Booking.find_by_id(booking_id)
        if not booking or str(booking['user_id']) != user_id:
            return jsonify({'success': False, 'message': 'Booking not found'})
        if booking.get('payment_status') == 'paid':
            return jsonify({'success': False, 'message': 'This booking is already paid'})

        if is_resend:
            existing_otp = PaymentOTP.find(user_id, booking_id)
            if existing_otp and existing_otp.get('payment_method'):
                payment_method = _normalize_payment_method(existing_otp.get('payment_method'))

        if not is_resend:
            validation_error = _validate_payment_details(
                payment_method,
                card_number,
                cvv,
                request.form.get('expiry', '').strip(),
                upi_id,
                bank_name,
                account_holder,
                qr_reference
            )
            if validation_error:
                return jsonify({'success': False, 'message': validation_error})

        otp_data = PaymentOTP.create_or_replace(user_id, booking_id, payment_method=payment_method)
        user = User.find_by_id(user_id)
        to_email = user.get('email', '') if user else ''
        customer_name = user.get('name', 'Traveler') if user else 'Traveler'

        if not to_email:
            return jsonify({'success': False, 'message': 'No registered email found in your profile.'})

        email_sent = send_payment_otp_email(to_email, customer_name, otp_data['otp_code'])
        if not email_sent:
            if current_app.debug or current_app.config.get('OTP_DEV_FALLBACK', False):
                return jsonify({
                    'success': True,
                    'message': 'Email unavailable in debug mode. Use the development OTP shown on next screen.',
                    'booking_id': str(booking['_id']),
                    'dev_otp_hint': otp_data['otp_code'],
                    'redirect': url_for(
                        'payment.otp_page',
                        booking_id=str(booking['_id']),
                        otp_hint=otp_data['otp_code']
                    )
                })
            return jsonify({
                'success': False,
                'message': 'Unable to send OTP email. Check MAIL_USERNAME/MAIL_PASSWORD and Gmail app password settings.'
            })

        return jsonify({
            'success': True,
            'message': 'OTP sent to your registered email.',
            'booking_id': str(booking['_id']),
            'payment_method': payment_method,
            'redirect': url_for('payment.otp_page', booking_id=str(booking['_id']))
        })
    except Exception:
        return jsonify({'success': False, 'message': 'Something went wrong while sending OTP.'}), 500


@payment_bp.route('/otp-page/<booking_id>', methods=['GET'])
@payment_bp.route('/payment/otp-page/<booking_id>', methods=['GET'])
@login_required
def otp_page(booking_id):
    user_id = session['user_id']
    booking = Booking.find_by_id(booking_id)
    if not booking or str(booking['user_id']) != user_id:
        flash('Booking not found.', 'error')
        return redirect(url_for('booking.history'))

    if booking.get('payment_status') == 'paid':
        flash('Payment is already completed for this booking.', 'info')
        return redirect(url_for('booking.history'))

    booking['_id'] = str(booking['_id'])
    otp_hint = request.args.get('otp_hint', '').strip()
    return render_template('otp.html', booking=booking, otp_expiry_seconds=120, otp_hint=otp_hint)


@payment_bp.route('/verify-otp', methods=['POST'])
@payment_bp.route('/payment/verify-otp', methods=['POST'])
@login_required
def verify_otp():
    user_id = session['user_id']
    booking_id = sanitize_text(request.form.get('booking_id'), 80)
    otp_code = request.form.get('otp', '').strip()

    try:
        if not booking_id or not otp_code or len(otp_code) != 6 or not otp_code.isdigit():
            return jsonify({'success': False, 'message': 'Please enter a valid 6-digit OTP.'})

        booking = Booking.find_by_id(booking_id)
        if not booking or str(booking['user_id']) != user_id:
            return jsonify({'success': False, 'message': 'Booking not found'})
        if booking.get('payment_status') == 'paid':
            return jsonify({'success': False, 'message': 'This booking is already paid'})

        otp_doc = PaymentOTP.find(user_id, booking_id)
        if not otp_doc:
            return jsonify({'success': False, 'message': 'OTP not found. Please resend OTP.'})

        if PaymentOTP.is_expired(otp_doc):
            PaymentOTP.delete(user_id, booking_id)
            return jsonify({'success': False, 'message': 'OTP expired. Please request a new OTP.'})

        attempts = int(otp_doc.get('attempts', 0))
        if attempts >= PaymentOTP.MAX_ATTEMPTS:
            PaymentOTP.delete(user_id, booking_id)
            return jsonify({'success': False, 'message': 'Maximum OTP attempts reached. Please request a new OTP.'})

        if otp_doc.get('otp_code') != otp_code:
            updated_attempts = PaymentOTP.increment_attempts(user_id, booking_id)
            if updated_attempts >= PaymentOTP.MAX_ATTEMPTS:
                PaymentOTP.delete(user_id, booking_id)
                return jsonify({'success': False, 'message': 'Maximum OTP attempts reached. Please request a new OTP.'})
            return jsonify({
                'success': False,
                'message': f'Invalid OTP. Attempts left: {PaymentOTP.MAX_ATTEMPTS - updated_attempts}'
            })

        PaymentOTP.mark_verified(user_id, booking_id)

        payment_method = _normalize_payment_method(otp_doc.get('payment_method', 'card'))

        txn = Transaction.create(user_id, booking_id, booking['amount'], 'success', payment_method=payment_method)
        Booking.update_status(booking_id, 'confirmed', 'paid')
        Listing.decrement_seats(str(booking['travel_id']), booking.get('passengers', 1))
        Booking.release_locks(user_id, str(booking['travel_id']))

        user = User.find_by_id(user_id)
        customer_name = user.get('name', 'Traveler') if user else 'Traveler'
        customer_email = user.get('email', '') if user else ''

        invoice_abs_path, invoice_static_path = generate_invoice_pdf(booking, customer_name)
        listing = Listing.find_by_id(str(booking['travel_id']))
        ticket_abs_path, ticket_static_path = generate_ticket_file(booking, listing)

        invoice_sent = send_invoice_email(
            customer_email,
            customer_name,
            booking,
            invoice_abs_path,
            ticket_file_path=ticket_abs_path
        )
        Booking.update_invoice_details(
            booking_id,
            invoice_static_path,
            invoice_sent,
            ticket_path=ticket_static_path,
            ticket_sent=invoice_sent
        )

        PaymentOTP.delete(user_id, booking_id)

        return jsonify({
            'success': True,
            'message': 'Payment successful! Booking confirmed and documents generated.',
            'transaction_ref': txn.get('transaction_ref', ''),
            'invoice_path': invoice_static_path,
            'ticket_path': ticket_static_path,
            'invoice_sent': invoice_sent,
            'payment_method': payment_method,
            'redirect': url_for('booking.history')
        })
    except Exception:
        return jsonify({'success': False, 'message': 'Unable to verify OTP right now. Please try again.'}), 500


@payment_bp.route('/payment/transactions')
@login_required
def transactions():
    user_id = session['user_id']
    page = int(request.args.get('page', 1))
    txns, total = Transaction.get_user_transactions(user_id, page)
    pages = (total + 9) // 10

    for t in txns:
        t['_id'] = str(t['_id'])
        t['user_id'] = str(t['user_id'])
        t['booking_id'] = str(t['booking_id'])

    return render_template('booking/transactions.html', transactions=txns, page=page, pages=pages)


def _validate_card(number):
    if not number or len(number) < 13 or len(number) > 19 or not number.isdigit():
        return False
    try:
        digits = [int(d) for d in number]
        checksum = 0
        for i, d in enumerate(reversed(digits)):
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            checksum += d
        return checksum % 10 == 0
    except ValueError:
        return False


def _normalize_payment_method(payment_method):
    method = (payment_method or 'card').strip().lower()
    allowed_methods = {'card', 'upi', 'netbanking', 'qr'}
    if method not in allowed_methods:
        return 'card'
    return method


def _validate_payment_details(
    payment_method,
    card_number,
    cvv,
    expiry,
    upi_id,
    bank_name,
    account_holder,
    qr_reference
):
    if payment_method == 'card':
        if not _validate_card(card_number):
            return 'Invalid card number.'
        if not cvv or len(cvv) < 3:
            return 'Invalid CVV.'
        if expiry and len(expiry) < 4:
            return 'Invalid card expiry.'
        return ''

    if payment_method == 'upi':
        if '@' not in upi_id or len(upi_id) < 5:
            return 'Please enter a valid UPI ID.'
        return ''

    if payment_method == 'netbanking':
        if not bank_name:
            return 'Please select a bank for NetBanking.'
        if len(account_holder) < 2:
            return 'Please enter account holder name.'
        return ''

    if payment_method == 'qr':
        if len(qr_reference) < 4:
            return 'Please enter the QR transaction reference.'
        return ''

    return 'Unsupported payment method.'


def _generate_qr_data_uri(booking):
    """Generate a UPI QR code as base64 data URI for the booking amount."""
    amount = booking.get('amount', 0)
    booking_ref = booking.get('booking_reference', str(booking.get('_id', '')))
    upi_string = (
        f"upi://pay?pa=travelgo@ybl"
        f"&pn=TravelGo"
        f"&am={amount:.2f}"
        f"&cu=INR"
        f"&tn=Booking-{booking_ref}"
    )
    qr = qrcode.QRCode(version=1, box_size=6, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(upi_string)
    qr.make(fit=True)
    img = qr.make_image(fill_color='#0f172a', back_color='#ffffff')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/png;base64,{b64}'
