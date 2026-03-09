"""Authentication Routes — Register, Login, Logout, Profile, Forgot Password (Session-based)"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
from email_validator import validate_email, EmailNotValidError
from models.user import User
from services.email_service import send_password_reset_email
from utils.validators import sanitize_text

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration."""
    if request.method == 'POST':
        name = sanitize_text(request.form.get('name', ''), 80)
        email = sanitize_text(request.form.get('email', ''), 120)
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        phone = sanitize_text(request.form.get('phone', ''), 20)

        if not all([name, email, password]):
            flash('All fields are required.', 'error')
            return render_template('auth/register.html')
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('auth/register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('auth/register.html')
        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError:
            flash('Please enter a valid email address.', 'error')
            return render_template('auth/register.html')
        if User.find_by_email(email):
            flash('Email already registered.', 'error')
            return render_template('auth/register.html')

        try:
            User.create(name, email, password, phone)
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'error')

    return render_template('auth/register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User login with Flask session."""
    if request.method == 'POST':
        email = sanitize_text(request.form.get('email', ''), 120)
        password = request.form.get('password', '')

        user = User.find_by_email(email)
        if user and User.verify_password(user, password):
            if user.get('blocked'):
                flash('Your account has been blocked.', 'error')
                return render_template('auth/login.html')

            session['user_id'] = str(user['_id'])
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            session['user_role'] = user.get('role', 'user')

            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('main.index'))
        else:
            flash('Invalid email or password.', 'error')

    return render_template('auth/login.html')


@auth_bp.route('/logout')
def logout():
    """Logout user by clearing session."""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/profile', methods=['GET', 'POST'])
def profile():
    """View and update user profile."""
    if not session.get('user_id'):
        return redirect(url_for('auth.login'))

    user = User.find_by_id(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        User.update_profile(session['user_id'], {'name': name, 'phone': phone})
        session['user_name'] = name
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('auth.profile'))

    return render_template('auth/profile.html', user=user)


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Request a password reset link via email."""
    if request.method == 'POST':
        email = sanitize_text(request.form.get('email', ''), 120).lower().strip()
        if not email:
            flash('Please enter your email address.', 'error')
            return render_template('auth/forgot_password.html')

        try:
            email = validate_email(email, check_deliverability=False).normalized
        except EmailNotValidError:
            flash('Please enter a valid email address.', 'error')
            return render_template('auth/forgot_password.html')

        user = User.find_by_email(email)
        # Always show the same message to prevent email enumeration
        if user:
            token = User.generate_reset_token(email)
            reset_link = url_for('auth.reset_password', token=token, _external=True)
            send_password_reset_email(email, user.get('name', 'Traveler'), reset_link)

        flash('If an account with that email exists, a password reset link has been sent.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html')


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Reset password using a valid token."""
    email = User.verify_reset_token(token)
    if not email:
        flash('Invalid or expired reset link. Please request a new one.', 'error')
        return redirect(url_for('auth.forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not password or len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('auth/reset_password.html', token=token)
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('auth/reset_password.html', token=token)

        user = User.find_by_email(email)
        if not user:
            flash('Account not found.', 'error')
            return redirect(url_for('auth.forgot_password'))

        User.update_password(str(user['_id']), password)
        flash('Password reset successfully! Please login with your new password.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html', token=token)
