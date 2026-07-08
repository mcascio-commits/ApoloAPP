from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Salle
from functools import wraps

salles_bp = Blueprint('salles', __name__)


def horairiste_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.est_horairiste:
            flash('Accès réservé à l\'horairiste.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


def _int_or_none(v):
    if v is None or v == '':
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


@salles_bp.route('/')
@login_required
def liste():
    salles = Salle.query.filter_by(actif=True).order_by(Salle.nom).all()
    return render_template('salles/liste.html', salles=salles)


@salles_bp.route('/ajouter', methods=['GET', 'POST'])
@login_required
@horairiste_required
def ajouter():
    if request.method == 'POST':
        db.session.add(Salle(
            nom=request.form['nom'].strip(),
            type=request.form['type'],
            partage_vestiaires='partage_vestiaires' in request.form,
            capacite_eleves=_int_or_none(request.form.get('capacite_eleves')),
            couleur=request.form.get('couleur', '#6b7280')
        ))
        db.session.commit()
        flash('Salle ajoutée.', 'success')
        return redirect(url_for('salles.liste'))
    return render_template('salles/form.html', salle=None)


@salles_bp.route('/modifier/<int:id>', methods=['GET', 'POST'])
@login_required
@horairiste_required
def modifier(id):
    salle = Salle.query.get_or_404(id)
    if request.method == 'POST':
        salle.nom = request.form['nom'].strip()
        salle.type = request.form['type']
        salle.partage_vestiaires = 'partage_vestiaires' in request.form
        salle.capacite_eleves = _int_or_none(request.form.get('capacite_eleves'))
        salle.couleur = request.form.get('couleur', '#6b7280')
        db.session.commit()
        flash('Salle mise à jour.', 'success')
        return redirect(url_for('salles.liste'))
    return render_template('salles/form.html', salle=salle)


@salles_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer(id):
    salle = Salle.query.get_or_404(id)
    salle.actif = False
    db.session.commit()
    flash('Salle désactivée.', 'success')
    return redirect(url_for('salles.liste'))
