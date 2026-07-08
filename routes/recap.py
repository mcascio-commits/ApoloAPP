from flask import Blueprint, render_template
from flask_login import login_required
from models import Groupe, Professeur, Placement, Attribution

recap_bp = Blueprint('recap', __name__)


@recap_bp.route('/')
@login_required
def index():
    # Récap par groupe
    groupes_recap = []
    for g in Groupe.query.filter_by(actif=True).order_by(Groupe.nom).all():
        nb_places = Placement.query.filter_by(groupe_id=g.id).count()
        groupes_recap.append({
            'groupe': g,
            'a_placer': g.nb_periodes,
            'places': nb_places,
            'restant': g.nb_periodes - nb_places
        })

    # Récap par prof
    profs_recap = []
    for p in Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all():
        heures_attr = p.heures_attribuees
        nb_places = Placement.query.filter_by(professeur_id=p.id).count()
        profs_recap.append({
            'prof': p,
            'heures_attribuees': heures_attr,
            'places': nb_places,
            'demi_jours_dus': p.nb_demi_jours_libres,
            'demi_jours_poses': p.nb_demi_jours_poses
        })

    return render_template('recap/index.html',
        groupes_recap=groupes_recap, profs_recap=profs_recap)
