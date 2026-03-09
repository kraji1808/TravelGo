"""E-ticket PDF generator using ReportLab canvas styling."""
import io
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas


def _draw_label_value(pdf, x, y, label, value):
    pdf.setFillColor(HexColor('#6b7280'))
    pdf.setFont('Helvetica', 9)
    pdf.drawString(x, y, label)
    pdf.setFillColor(HexColor('#0f172a'))
    pdf.setFont('Helvetica-Bold', 11)
    pdf.drawString(x, y - 14, value)


def generate_ticket_pdf(booking, listing):
    """Generate a styled PDF e-ticket for a confirmed booking."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    service_name = booking.get('travel_name', '') or (listing.get('name', '') if listing else 'Travel Service')
    route = f"{booking.get('source', 'N/A')} -> {booking.get('destination', 'N/A')}"
    seat_text = ', '.join(booking.get('seat_numbers', [])) or 'Auto-assigned'
    booking_date = str(booking.get('booking_date', ''))[:19] or 'N/A'

    # Background card
    card_x = 36
    card_y = 86
    card_w = width - 72
    card_h = height - 122

    pdf.setFillColor(HexColor('#f8fafc'))
    pdf.roundRect(card_x, card_y, card_w, card_h, 14, fill=1, stroke=0)

    # Top gradient-like band (using solid fallback colors)
    pdf.setFillColor(HexColor('#0b5ed7'))
    pdf.roundRect(card_x, card_y + card_h - 92, card_w, 92, 14, fill=1, stroke=0)
    pdf.setFillColor(HexColor('#1d4ed8'))
    pdf.rect(card_x, card_y + card_h - 92, card_w, 46, fill=1, stroke=0)

    pdf.setFillColor(white)
    pdf.setFont('Helvetica-Bold', 24)
    pdf.drawString(card_x + 22, card_y + card_h - 42, 'TravelGo E-Ticket')
    pdf.setFont('Helvetica', 11)
    pdf.drawString(card_x + 22, card_y + card_h - 62, 'Booking confirmed. Please carry a valid photo ID.')

    # PNR badge
    pdf.setFillColor(HexColor('#e2e8f0'))
    pdf.roundRect(card_x + card_w - 190, card_y + card_h - 78, 160, 36, 8, fill=1, stroke=0)
    pdf.setFillColor(HexColor('#0f172a'))
    pdf.setFont('Helvetica-Bold', 10)
    pdf.drawString(card_x + card_w - 178, card_y + card_h - 57, 'PNR')
    pdf.setFont('Helvetica-Bold', 13)
    pdf.drawString(card_x + card_w - 140, card_y + card_h - 57, booking.get('pnr', 'N/A'))

    left = card_x + 22
    right = card_x + card_w / 2 + 10
    y_start = card_y + card_h - 130

    _draw_label_value(pdf, left, y_start, 'SERVICE', service_name)
    _draw_label_value(pdf, right, y_start, 'TYPE', booking.get('travel_type', '').title() or 'N/A')

    _draw_label_value(pdf, left, y_start - 48, 'ROUTE', route)
    _draw_label_value(pdf, right, y_start - 48, 'TRAVEL DATE', booking.get('travel_date', 'N/A'))

    _draw_label_value(pdf, left, y_start - 96, 'PASSENGERS', str(booking.get('passengers', 1)))
    _draw_label_value(pdf, right, y_start - 96, 'CLASS', booking.get('class_type', 'Standard') or 'Standard')

    _draw_label_value(pdf, left, y_start - 144, 'SEATS', seat_text)
    _draw_label_value(pdf, right, y_start - 144, 'BOOKING REF', booking.get('booking_reference', 'N/A'))

    # Divider
    pdf.setStrokeColor(HexColor('#cbd5e1'))
    pdf.setLineWidth(1)
    pdf.line(card_x + 16, card_y + 220, card_x + card_w - 16, card_y + 220)

    # Fare summary block
    pdf.setFillColor(HexColor('#eff6ff'))
    pdf.roundRect(card_x + 20, card_y + 118, card_w - 40, 84, 10, fill=1, stroke=0)
    _draw_label_value(pdf, card_x + 32, card_y + 182, 'AMOUNT PAID', f"INR {booking.get('amount', 0):,.2f}")
    _draw_label_value(pdf, card_x + 250, card_y + 182, 'PAYMENT STATUS', booking.get('payment_status', '').title() or 'Paid')
    _draw_label_value(pdf, card_x + 32, card_y + 138, 'BOOKING DATE', booking_date)
    _draw_label_value(pdf, card_x + 250, card_y + 138, 'BOOKING STATUS', booking.get('status', '').title() or 'Confirmed')

    # Footer notes
    pdf.setFillColor(HexColor('#334155'))
    pdf.setFont('Helvetica', 9)
    pdf.drawString(card_x + 22, card_y + 74, '1. Reach the boarding point at least 30 minutes before departure.')
    pdf.drawString(card_x + 22, card_y + 58, '2. Keep this ticket and your ID available during verification.')
    pdf.drawString(card_x + 22, card_y + 42, '3. For support, contact support@travelgo.com')

    pdf.setFillColor(HexColor('#0f172a'))
    pdf.setFont('Helvetica-Bold', 10)
    pdf.drawRightString(card_x + card_w - 22, card_y + 22, 'Powered by TravelGo')

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
