from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from models import db, Utilisateur

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
    if Utilisateur.query.count() == 0:
        return redirect(url_for('auth.init_admin'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = Utilisateur.query.filter_by(email=email, actif=True).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard.index'))
        flash('Email ou mot de passe incorrect.', 'danger')
    return render_template('auth/login.html')


@auth_bp.route('/init-admin', methods=['GET', 'POST'])
def init_admin():
    if Utilisateur.query.count() > 0:
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        u = Utilisateur(
            nom=request.form['nom'].strip(),
            email=request.form['email'].strip().lower(),
            role='horairiste'
        )
        u.set_password(request.form['password'])
        db.session.add(u)
        db.session.commit()
        login_user(u)
        flash('Compte créé. Bienvenue dans Apollo !', 'success')
        return redirect(url_for('dashboard.index'))
    return render_template('auth/init_admin.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))
