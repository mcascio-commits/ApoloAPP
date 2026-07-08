from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Utilisateur
from functools import wraps

users_bp = Blueprint('users', __name__)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.est_horairiste:
            flash('Accès réservé aux administrateurs.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


@users_bp.route('/')
@login_required
@admin_required
def liste():
    users = Utilisateur.query.order_by(Utilisateur.nom).all()
    return render_template('users/liste.html', users=users)


@users_bp.route('/ajouter', methods=['GET', 'POST'])
@login_required
@admin_required
def ajouter():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        if Utilisateur.query.filter_by(email=email).first():
            flash('Un compte existe déjà avec cet email.', 'danger')
            return redirect(url_for('users.ajouter'))
        u = Utilisateur(
            nom=request.form['nom'].strip(),
            email=email,
            role=request.form.get('role', 'consultation')
        )
        u.set_password(request.form['password'])
        db.session.add(u)
        db.session.commit()
        flash(f'Compte créé pour {u.nom}. Communiquez-lui le mot de passe temporaire.', 'success')
        return redirect(url_for('users.liste'))
    return render_template('users/form.html', user=None)


@users_bp.route('/modifier/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def modifier(id):
    u = Utilisateur.query.get_or_404(id)
    if request.method == 'POST':
        # Empêcher de retirer le dernier admin
        nouveau_role = request.form.get('role', 'consultation')
        if u.role == 'horairiste' and nouveau_role != 'horairiste':
            nb_admins = Utilisateur.query.filter_by(role='horairiste', actif=True).count()
            if nb_admins <= 1:
                flash('Impossible : il doit rester au moins un administrateur.', 'danger')
                return redirect(url_for('users.modifier', id=id))
        u.nom = request.form['nom'].strip()
        u.email = request.form['email'].strip().lower()
        u.role = nouveau_role
        db.session.commit()
        flash('Compte mis à jour.', 'success')
        return redirect(url_for('users.liste'))
    return render_template('users/form.html', user=u)


@users_bp.route('/reset-password/<int:id>', methods=['POST'])
@login_required
@admin_required
def reset_password(id):
    u = Utilisateur.query.get_or_404(id)
    nouveau = request.form.get('password', '').strip()
    if len(nouveau) < 8:
        flash('Le mot de passe doit faire au moins 8 caractères.', 'danger')
        return redirect(url_for('users.modifier', id=id))
    u.set_password(nouveau)
    db.session.commit()
    flash(f'Mot de passe réinitialisé pour {u.nom}.', 'success')
    return redirect(url_for('users.modifier', id=id))


@users_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@admin_required
def supprimer(id):
    u = Utilisateur.query.get_or_404(id)
    if u.id == current_user.id:
        flash('Vous ne pouvez pas supprimer votre propre compte.', 'danger')
        return redirect(url_for('users.liste'))
    if u.role == 'horairiste':
        nb_admins = Utilisateur.query.filter_by(role='horairiste', actif=True).count()
        if nb_admins <= 1:
            flash('Impossible : il doit rester au moins un administrateur.', 'danger')
            return redirect(url_for('users.liste'))
    db.session.delete(u)
    db.session.commit()
    flash('Compte supprimé.', 'success')
    return redirect(url_for('users.liste'))
