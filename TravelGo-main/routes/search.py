"""Search Routes — Unified Travel Search with Filters"""
from flask import Blueprint, render_template, request, jsonify, session
from models.listing import Listing
from models.user import User
from utils.validators import parse_positive_int, sanitize_text

search_bp = Blueprint('search', __name__, url_prefix='/search')


@search_bp.route('/')
def search_page():
    """Render search page."""
    travel_type = request.args.get('type', 'flight')
    return render_template('booking/search.html', travel_type=travel_type)


@search_bp.route('/api')
def search_api():
    """API endpoint for search with filters, sorting, pagination."""
    filters = {
        'type': sanitize_text(request.args.get('type', ''), 20),
        'source': sanitize_text(request.args.get('source', ''), 80),
        'destination': sanitize_text(request.args.get('destination', ''), 80),
        'travel_date': sanitize_text(request.args.get('travel_date', ''), 20),
        'min_price': request.args.get('min_price', ''),
        'max_price': request.args.get('max_price', ''),
        'class_type': sanitize_text(request.args.get('class_type', ''), 20),
    }
    filters = {k: v for k, v in filters.items() if v}

    page = parse_positive_int(request.args.get('page'), default=1, minimum=1, maximum=500)
    per_page = parse_positive_int(request.args.get('per_page'), default=12, minimum=1, maximum=50)
    sort_by = request.args.get('sort_by', 'dynamic_price')
    sort_order = -1 if str(request.args.get('sort_order', '1')) == '-1' else 1

    listings, total = Listing.search(filters, page, per_page, sort_by, sort_order)

    # Track search history if logged in
    user_id = session.get('user_id')
    if user_id and filters.get('destination'):
        try:
            User.add_search_history(user_id, {
                'destination': filters.get('destination', ''),
                'type': filters.get('type', ''),
                'date': filters.get('travel_date', '')
            })
        except Exception:
            pass

    for l in listings:
        l['_id'] = str(l['_id'])
        if l.get('created_at'):
            l['created_at'] = l['created_at'].isoformat()

    return jsonify({
        'listings': listings,
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': (total + per_page - 1) // per_page
    })
