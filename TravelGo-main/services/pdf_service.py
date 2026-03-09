"""PDF invoice generation service."""
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from utils.ticket import generate_ticket_pdf


def generate_invoice_pdf(booking, customer_name, company_name='TravelGo'):
    """Generate invoice PDF and return absolute path and static path."""
    booking_id = str(booking.get('_id', 'unknown'))
    file_name = f'invoice_{booking_id}.pdf'
    invoices_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'invoices')
    os.makedirs(invoices_dir, exist_ok=True)
    absolute_path = os.path.join(invoices_dir, file_name)
    static_path = f'/static/invoices/{file_name}'

    pdf = canvas.Canvas(absolute_path, pagesize=A4)
    width, height = A4

    y = height - 50
    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(50, y, f'{company_name} - Invoice')

    y -= 35
    pdf.setFont('Helvetica', 11)
    pdf.drawString(50, y, f'Date: {datetime.now().strftime("%Y-%m-%d %H:%M")}')

    y -= 25
    pdf.drawString(50, y, f'Booking ID: {booking_id}')
    y -= 20
    pdf.drawString(50, y, f'Customer Name: {customer_name}')

    y -= 30
    pdf.setFont('Helvetica-Bold', 12)
    pdf.drawString(50, y, 'Travel Details')

    y -= 20
    pdf.setFont('Helvetica', 11)
    pdf.drawString(50, y, f"Type: {booking.get('travel_type', '-')}")
    y -= 18
    pdf.drawString(50, y, f"Route: {booking.get('source', '-')} -> {booking.get('destination', '-')}")
    y -= 18
    pdf.drawString(50, y, f"Travel Date: {booking.get('travel_date', '-')}")
    y -= 18
    pdf.drawString(50, y, f"Passengers: {booking.get('passengers', 1)}")

    y -= 28
    pdf.setFont('Helvetica-Bold', 12)
    pdf.drawString(50, y, f"Amount Paid: INR {booking.get('amount', 0)}")
    y -= 18
    pdf.drawString(50, y, 'Payment Status: SUCCESS')

    y -= 40
    pdf.setFont('Helvetica', 10)
    pdf.drawString(50, y, 'Thank you for booking with TravelGo. For support contact: support@travelgo.com')

    pdf.showPage()
    pdf.save()

    return absolute_path, static_path


def generate_ticket_file(booking, listing):
    """Generate ticket PDF file and return absolute/static paths."""
    booking_id = str(booking.get('_id', 'unknown'))
    file_name = f'ticket_{booking_id}.pdf'
    tickets_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'invoices')
    os.makedirs(tickets_dir, exist_ok=True)
    absolute_path = os.path.join(tickets_dir, file_name)
    static_path = f'/static/invoices/{file_name}'

    pdf_bytes = generate_ticket_pdf(booking, listing)
    with open(absolute_path, 'wb') as ticket_file:
        ticket_file.write(pdf_bytes)

    return absolute_path, static_path
