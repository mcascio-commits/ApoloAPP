from flask import Blueprint, render_template
from flask_login import login_required
from models import Groupe, Professeur, Salle, Placement, Plage, Attribution

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
def index():
    nb_groupes = Groupe.query.filter_by(actif=True).count()
    nb_profs = Professeur.query.filter_by(actif=True).count()
    nb_salles = Salle.query.filter_by(actif=True).count()
    nb_placements = Placement.query.count()

    # Heures totales à placer vs placées
    total_a_placer = 0
    for g in Groupe.query.filter_by(actif=True).all():
        total_a_placer += g.nb_periodes

    nb_plages = Plage.query.count()

    # Conflits actuels
    nb_conflits = Placement.query.filter_by(a_conflit=True).count()

    return render_template('dashboard.html',
        nb_groupes=nb_groupes, nb_profs=nb_profs, nb_salles=nb_salles,
        nb_placements=nb_placements, total_a_placer=total_a_placer,
        nb_plages=nb_plages, nb_conflits=nb_conflits)
