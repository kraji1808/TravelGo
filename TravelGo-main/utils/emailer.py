"""SMTP-ready email helper."""
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import smtplib

from config import Config


def send_email(to_email, subject, html_content, text_content=''):
    """Send email via SMTP if configured. Returns bool."""
    if not Config.MAIL_ENABLED:
        return False

    if not to_email:
        return False

    message = MIMEMultipart('alternative')
    message['Subject'] = subject
    message['From'] = Config.MAIL_FROM
    message['To'] = to_email

    if text_content:
        message.attach(MIMEText(text_content, 'plain', 'utf-8'))
    message.attach(MIMEText(html_content, 'html', 'utf-8'))

    server = None
    try:
        if Config.MAIL_USE_SSL:
            server = smtplib.SMTP_SSL(Config.MAIL_HOST, Config.MAIL_PORT, timeout=10)
        else:
            server = smtplib.SMTP(Config.MAIL_HOST, Config.MAIL_PORT, timeout=10)
            if Config.MAIL_USE_TLS:
                server.starttls()

        if Config.MAIL_USERNAME and Config.MAIL_PASSWORD:
            server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)

        server.sendmail(Config.MAIL_FROM, [to_email], message.as_string())
        return True
    except Exception:
        return False
    finally:
        if server:
            try:
                server.quit()
            except Exception:
                pass


def send_booking_confirmation(to_email, user_name, booking, transaction_ref=''):
    """Send booking confirmation email template."""
    booking_ref = booking.get('booking_reference', booking.get('pnr', 'N/A'))
    subject = f"TravelGo Booking Confirmed - {booking_ref}"
    text = (
        f"Hi {user_name},\n\n"
        f"Your booking is confirmed.\n"
        f"Booking ID: {booking_ref}\n"
        f"PNR: {booking.get('pnr', 'N/A')}\n"
        f"Route: {booking.get('source', '')} -> {booking.get('destination', '')}\n"
        f"Travel Date: {booking.get('travel_date', '')}\n"
        f"Amount Paid: ₹{booking.get('amount', 0)}\n"
        f"Transaction Ref: {transaction_ref or 'N/A'}\n\n"
        "Thank you for choosing TravelGo."
    )
    html = f"""
    <div style=\"font-family:Arial,sans-serif;line-height:1.6;color:#111\">
      <h2>✅ Booking Confirmed</h2>
      <p>Hi {user_name},</p>
      <p>Your booking with TravelGo is confirmed.</p>
      <ul>
        <li><strong>Booking ID:</strong> {booking_ref}</li>
        <li><strong>PNR:</strong> {booking.get('pnr', 'N/A')}</li>
        <li><strong>Route:</strong> {booking.get('source', '')} → {booking.get('destination', '')}</li>
        <li><strong>Travel Date:</strong> {booking.get('travel_date', '')}</li>
        <li><strong>Amount Paid:</strong> ₹{booking.get('amount', 0)}</li>
        <li><strong>Transaction Ref:</strong> {transaction_ref or 'N/A'}</li>
      </ul>
      <p>Thank you for choosing TravelGo.</p>
    </div>
    """
    return send_email(to_email, subject, html, text)
