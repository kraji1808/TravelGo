"""TravelGo — Main Flask Application"""
from flask import Flask, render_template, redirect, url_for, session, g, Blueprint, request, abort
from flask_socketio import SocketIO
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from config import Config
from utils.security import issue_csrf_token, get_submitted_csrf_token, validate_csrf_token

# Initialize extensions
socketio = SocketIO()
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per hour"])


def create_app():
    """Flask application factory."""
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

    # Initialize extensions
    socketio.init_app(app, cors_allowed_origins="*")
    limiter.init_app(app)

    # ------ Session-based Auth: before_request loads user ------
    @app.before_request
    def load_user():
        g.user = None

        if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'} and Config.CSRF_ENABLED:
            if not request.path.startswith('/socket.io'):
                submitted_token = get_submitted_csrf_token()
                if not validate_csrf_token(submitted_token):
                    abort(400, description='CSRF token missing or invalid.')

        user_id = session.get('user_id')
        if user_id:
            from models.user import User
            user = User.find_by_id(user_id)
            if user:
                g.user = {
                    'logged_in': True,
                    'user_id': str(user['_id']),
                    'name': user.get('name', ''),
                    'email': user.get('email', ''),
                    'role': user.get('role', 'user')
                }

    # Context processor — inject user info into all templates
    @app.context_processor
    def inject_user():
        csrf_token = issue_csrf_token(Config.CSRF_TOKEN_TTL_SECONDS)
        if g.user:
            return {'current_user': g.user, 'csrf_token': csrf_token}
        return {
            'current_user': {'logged_in': False, 'name': '', 'email': '', 'role': 'user', 'user_id': ''},
            'csrf_token': csrf_token
        }

    # Register blueprints
    from routes.auth import auth_bp
    from routes.search import search_bp
    from routes.booking import booking_bp
    from routes.payment import payment_bp
    from routes.admin import admin_bp
    from routes.notifications import notifications_bp, register_socketio_events
    from routes.extras import extras_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(extras_bp)

    # Register SocketIO events
    register_socketio_events(socketio)

    # Main blueprint for landing page
    main_bp = Blueprint('main', __name__)

    @main_bp.route('/')
    def index():
        from models.listing import Listing
        popular = Listing.get_popular_destinations(8)
        for p in popular:
            p['_id'] = str(p['_id']) if p.get('_id') else ''
        return render_template('index.html', popular_destinations=popular)

    app.register_blueprint(main_bp)

    # Redirect root to main.index
    @app.route('/_root')
    def _root():
        return redirect(url_for('main.index'))

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('errors/500.html'), 500

    return app


# Create app instance
app = create_app()

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
