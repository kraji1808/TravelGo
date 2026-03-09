"""Trip history analytics helpers."""
from collections import Counter


def build_trip_analytics(bookings):
    """Build lightweight user travel analytics from booking list."""
    total = len(bookings)
    if total == 0:
        return {
            'total_trips': 0,
            'total_spent': 0,
            'favorite_destination': None,
            'most_used_type': None,
            'avg_ticket_value': 0,
        }

    destinations = Counter(b.get('destination', '') for b in bookings if b.get('destination'))
    types = Counter(b.get('travel_type', '') for b in bookings if b.get('travel_type'))
    spent = sum(float(b.get('amount', 0) or 0) for b in bookings if b.get('payment_status') == 'paid')

    return {
        'total_trips': total,
        'total_spent': round(spent, 2),
        'favorite_destination': destinations.most_common(1)[0][0] if destinations else None,
        'most_used_type': types.most_common(1)[0][0] if types else None,
        'avg_ticket_value': round(spent / total, 2) if total else 0,
    }
