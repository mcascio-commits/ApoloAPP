from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Niveau
from functools import wraps

niveaux_bp = Blueprint('niveaux', __name__)


def horairiste_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.est_horairiste:
            flash('Accès réservé à l\'horairiste.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


@niveaux_bp.route('/')
@login_required
def liste():
    niveaux = Niveau.query.order_by(Niveau.ordre, Niveau.nom).all()
    return render_template('niveaux/liste.html', niveaux=niveaux)


@niveaux_bp.route('/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter():
    db.session.add(Niveau(
        nom=request.form['nom'].strip(),
        heures_defaut=float(request.form.get('heures_defaut', 2) or 2),
        ordre=int(request.form.get('ordre', 0) or 0)
    ))
    db.session.commit()
    flash('Niveau ajouté.', 'success')
    return redirect(url_for('niveaux.liste'))


@niveaux_bp.route('/modifier/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def modifier(id):
    n = Niveau.query.get_or_404(id)
    n.nom = request.form['nom'].strip()
    n.heures_defaut = float(request.form.get('heures_defaut', 2) or 2)
    n.ordre = int(request.form.get('ordre', 0) or 0)
    db.session.commit()
    flash('Niveau mis à jour.', 'success')
    return redirect(url_for('niveaux.liste'))


@niveaux_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer(id):
    n = Niveau.query.get_or_404(id)
    db.session.delete(n)
    db.session.commit()
    flash('Niveau supprimé.', 'success')
    return redirect(url_for('niveaux.liste'))
