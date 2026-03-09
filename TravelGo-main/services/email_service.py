"""Email service for payment OTP and invoice delivery."""
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import parseaddr
import os
import smtplib
from config import Config


def _build_server():
    if Config.MAIL_USE_SSL:
        server = smtplib.SMTP_SSL(Config.MAIL_HOST, Config.MAIL_PORT, timeout=15)
        server.ehlo()
        return server

    server = smtplib.SMTP(Config.MAIL_HOST, Config.MAIL_PORT, timeout=15)
    server.ehlo()
    if Config.MAIL_USE_TLS:
        server.starttls()
        server.ehlo()
    return server


def _resolve_login_username():
    """Use explicit username, otherwise fall back to MAIL_FROM address."""
    username = (Config.MAIL_USERNAME or '').strip()
    if username:
        return username

    _, from_email = parseaddr(Config.MAIL_FROM or '')
    return (from_email or '').strip()


def send_html_email(to_email, subject, html_content, text_content='', attachment_path=None, attachment_paths=None):
    """Send HTML email and optional attachment."""
    smtp_available = bool(_resolve_login_username() and Config.MAIL_PASSWORD)
    if not (Config.MAIL_ENABLED or smtp_available):
        return False

    if not to_email:
        return False

    msg = MIMEMultipart()
    msg['Subject'] = subject
    login_username = _resolve_login_username()
    sender_header = Config.MAIL_FROM or login_username
    msg['From'] = sender_header
    msg['To'] = to_email

    if text_content:
        msg.attach(MIMEText(text_content, 'plain', 'utf-8'))
    msg.attach(MIMEText(html_content, 'html', 'utf-8'))

    files_to_attach = []
    if attachment_path:
        files_to_attach.append(attachment_path)
    if attachment_paths:
        files_to_attach.extend([p for p in attachment_paths if p])

    for file_path in files_to_attach:
        if not os.path.exists(file_path):
            continue
        with open(file_path, 'rb') as file_handle:
            part = MIMEApplication(file_handle.read(), Name=os.path.basename(file_path))
        part['Content-Disposition'] = f'attachment; filename="{os.path.basename(file_path)}"'
        msg.attach(part)

    server = None
    try:
        server = _build_server()
        if login_username and Config.MAIL_PASSWORD:
            server.login(login_username, Config.MAIL_PASSWORD)
        _, parsed_sender = parseaddr(sender_header or '')
        sender = parsed_sender or login_username
        if not sender:
            return False
        server.sendmail(sender, [to_email], msg.as_string())
        return True
    except Exception as exc:
        print(f"[email_service] Failed to send email: {exc}")
        return False
    finally:
        if server:
            try:
                server.quit()
            except Exception:
                pass


def send_payment_otp_email(to_email, customer_name, otp_code):
    """Send OTP email for payment verification."""
    subject = 'TravelGo Payment OTP Verification'
    text = (
        f"Hi {customer_name},\n\n"
        f"Your payment OTP is: {otp_code}\n"
        "This OTP is valid for 2 minutes.\n\n"
        "If you did not initiate this request, please ignore this email.\n"
        "- TravelGo Support"
    )
    html = f"""
    <div style=\"font-family:Arial,sans-serif;line-height:1.6;color:#111\">
      <h2>🔐 Payment OTP</h2>
      <p>Hi {customer_name},</p>
      <p>Your one-time password for confirming payment is:</p>
      <p style=\"font-size:28px;font-weight:700;letter-spacing:4px;margin:16px 0\">{otp_code}</p>
      <p>This OTP expires in <strong>2 minutes</strong>.</p>
      <p>If this wasn't you, ignore this email.</p>
      <hr>
      <p style=\"font-size:12px;color:#666\">TravelGo Support • support@travelgo.com</p>
    </div>
    """
    return send_html_email(to_email, subject, html, text)


def send_password_reset_email(to_email, customer_name, reset_link):
    """Send password reset link email."""
    subject = 'TravelGo — Reset Your Password'
    text = (
        f"Hi {customer_name},\n\n"
        "We received a request to reset your password.\n"
        f"Click here to reset: {reset_link}\n\n"
        "This link is valid for 30 minutes.\n"
        "If you did not request this, please ignore this email.\n\n"
        "- TravelGo Support"
    )
    html = f"""
    <div style="font-family:Arial,sans-serif;line-height:1.6;color:#111;max-width:520px;margin:auto">
      <h2 style="color:#1a73e8">Reset Your Password</h2>
      <p>Hi {customer_name},</p>
      <p>We received a request to reset your TravelGo account password.</p>
      <p style="margin:24px 0">
        <a href="{reset_link}"
           style="display:inline-block;padding:12px 32px;background:#1a73e8;color:#fff;
                  border-radius:8px;text-decoration:none;font-weight:600">
          Reset Password
        </a>
      </p>
      <p style="font-size:13px;color:#666">
        Or copy this link into your browser:<br>
        <span style="word-break:break-all">{reset_link}</span>
      </p>
      <p>This link expires in <strong>30 minutes</strong>.</p>
      <p>If you didn't request a password reset, ignore this email.</p>
      <hr>
      <p style="font-size:12px;color:#666">TravelGo Support &bull; support@travelgo.com</p>
    </div>
    """
    return send_html_email(to_email, subject, html, text)


def send_invoice_email(to_email, customer_name, booking, invoice_file_path, ticket_file_path=None):
    """Send booking confirmation with invoice attachment."""
    booking_ref = booking.get('booking_reference') or str(booking.get('_id'))
    subject = f'TravelGo Booking Confirmed - {booking_ref}'
    text = (
        f"Hi {customer_name},\n\n"
        "Your booking has been confirmed successfully.\n"
        f"Booking ID: {booking_ref}\n"
        f"Travel: {booking.get('source', '')} -> {booking.get('destination', '')}\n"
        f"Date: {booking.get('travel_date', '')}\n"
        f"Amount Paid: ₹{booking.get('amount', 0)}\n\n"
        "Your invoice is attached with this email.\n"
        "Thank you for choosing TravelGo!\n\n"
        "Need help? Contact support@travelgo.com"
    )
    html = f"""
    <div style=\"font-family:Arial,sans-serif;line-height:1.6;color:#111\">
      <h2>✅ Booking Confirmed</h2>
      <p>Hi {customer_name},</p>
      <p>Your booking has been confirmed. Please find your invoice attached.</p>
      <ul>
        <li><strong>Booking ID:</strong> {booking_ref}</li>
        <li><strong>Travel:</strong> {booking.get('source', '')} → {booking.get('destination', '')}</li>
        <li><strong>Date:</strong> {booking.get('travel_date', '')}</li>
        <li><strong>Amount Paid:</strong> ₹{booking.get('amount', 0)}</li>
        <li><strong>Payment Status:</strong> SUCCESS</li>
      </ul>
      <p>Thank you for choosing TravelGo.</p>
      <hr>
      <p style=\"font-size:12px;color:#666\">TravelGo Support • support@travelgo.com</p>
    </div>
    """
    attachments = [invoice_file_path]
    if ticket_file_path:
        attachments.append(ticket_file_path)

    return send_html_email(
        to_email,
        subject,
        html,
        text,
        attachment_paths=attachments
    )
