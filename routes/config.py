from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Plage, DemiJour
from functools import wraps
from datetime import time as dtime

config_bp = Blueprint('config', __name__)


def horairiste_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.est_horairiste:
            flash('Accès réservé à l\'horairiste.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


def _parse_time(s):
    if not s:
        return None
    h, m = s.split(':')
    return dtime(int(h), int(m))


@config_bp.route('/')
@login_required
def index():
    plages = Plage.query.order_by(Plage.numero).all()
    demi_jours = DemiJour.query.order_by(DemiJour.jour, DemiJour.moment).all()
    return render_template('config/index.html', plages=plages, demi_jours=demi_jours)


@config_bp.route('/plage/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter_plage():
    num = int(request.form['numero'])
    db.session.add(Plage(
        numero=num,
        label=request.form.get('label', '').strip() or f'P{num}',
        heure_debut=_parse_time(request.form['heure_debut']),
        heure_fin=_parse_time(request.form['heure_fin']),
        moment=request.form.get('moment') or None
    ))
    db.session.commit()
    flash('Plage ajoutée.', 'success')
    return redirect(url_for('config.index'))


@config_bp.route('/plage/modifier/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def modifier_plage(id):
    p = Plage.query.get_or_404(id)
    p.numero = int(request.form['numero'])
    p.label = request.form.get('label', '').strip() or f'P{p.numero}'
    p.heure_debut = _parse_time(request.form['heure_debut'])
    p.heure_fin = _parse_time(request.form['heure_fin'])
    p.moment = request.form.get('moment') or None
    db.session.commit()
    flash('Plage mise à jour.', 'success')
    return redirect(url_for('config.index'))


@config_bp.route('/plage/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer_plage(id):
    p = Plage.query.get_or_404(id)
    db.session.delete(p)
    db.session.commit()
    flash('Plage supprimée.', 'success')
    return redirect(url_for('config.index'))


@config_bp.route('/demi-jour/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter_demi_jour():
    db.session.add(DemiJour(
        nom=request.form['nom'].strip(),
        jour=request.form['jour'],
        moment=request.form['moment']
    ))
    db.session.commit()
    flash('Demi-jour ajouté.', 'success')
    return redirect(url_for('config.index'))


@config_bp.route('/demi-jour/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer_demi_jour(id):
    dj = DemiJour.query.get_or_404(id)
    db.session.delete(dj)
    db.session.commit()
    flash('Demi-jour supprimé.', 'success')
    return redirect(url_for('config.index'))
