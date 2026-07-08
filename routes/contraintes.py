from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Contrainte, Professeur, Salle, Groupe, Plage
from functools import wraps

contraintes_bp = Blueprint('contraintes', __name__)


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


@contraintes_bp.route('/')
@login_required
def index():
    contraintes = Contrainte.query.order_by(Contrainte.categorie).all()
    profs = Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all()
    salles = Salle.query.filter_by(actif=True).order_by(Salle.nom).all()
    groupes = Groupe.query.filter_by(actif=True).order_by(Groupe.nom).all()
    plages = Plage.query.order_by(Plage.numero).all()
    return render_template('contraintes/index.html',
        contraintes=contraintes, profs=profs, salles=salles,
        groupes=groupes, plages=plages)


@contraintes_bp.route('/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter():
    categorie = request.form['categorie']
    c = Contrainte(
        categorie=categorie,
        professeur_id=_int_or_none(request.form.get('professeur_id')) if categorie == 'prof' else None,
        salle_id=_int_or_none(request.form.get('salle_id')) if categorie == 'salle' else None,
        groupe_id=_int_or_none(request.form.get('groupe_id')) if categorie == 'groupe' else None,
        jour=request.form.get('jour') or None,
        plage_id=_int_or_none(request.form.get('plage_id')),
        motif=request.form.get('motif', '').strip() or None
    )
    db.session.add(c)
    db.session.commit()
    flash('Contrainte ajoutée.', 'success')
    return redirect(url_for('contraintes.index'))


@contraintes_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer(id):
    c = Contrainte.query.get_or_404(id)
    db.session.delete(c)
    db.session.commit()
    flash('Contrainte supprimée.', 'success')
    return redirect(url_for('contraintes.index'))
