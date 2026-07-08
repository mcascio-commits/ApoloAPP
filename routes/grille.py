from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from models import (db, Groupe, Professeur, Salle, Plage, Placement,
                    Attribution, Contrainte, CongeProf, DemiJour, ANNEE_SCOLAIRE)

grille_bp = Blueprint('grille', __name__)

JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi']


@grille_bp.route('/')
@login_required
def index():
    vue = request.args.get('vue', 'ecole')        # ecole / salle / groupe
    salle_id = request.args.get('salle_id', type=int)

    plages = Plage.query.order_by(Plage.numero).all()
    salles = Salle.query.filter_by(actif=True).order_by(Salle.nom).all()
    groupes = Groupe.query.filter_by(actif=True).order_by(Groupe.nom).all()

    # Étiquettes à placer : une par attribution (groupe + prof)
    etiquettes = []
    for g in groupes:
        nb_places = Placement.query.filter_by(groupe_id=g.id).count()
        if g.attributions:
            for a in g.attributions:
                etiquettes.append({
                    'type': 'attribution',
                    'attribution_id': a.id,
                    'groupe_id': g.id,
                    'professeur_id': a.professeur_id,
                    'label_groupe': g.nom,
                    'label_prof': a.professeur.nom_complet,
                    'couleur': g.couleur,
                    'heures': float(a.heures)
                })
        else:
            etiquettes.append({
                'type': 'groupe',
                'attribution_id': None,
                'groupe_id': g.id,
                'professeur_id': None,
                'label_groupe': g.nom,
                'label_prof': '(sans prof)',
                'couleur': g.couleur,
                'heures': g.nb_periodes
            })

    # Placements existants
    placements = Placement.query.filter_by(annee_scolaire=ANNEE_SCOLAIRE).all()
    placements_data = []
    for p in placements:
        placements_data.append({
            'id': p.id,
            'jour': p.jour,
            'plage_id': p.plage_id,
            'salle_id': p.salle_id,
            'groupe_id': p.groupe_id,
            'professeur_id': p.professeur_id,
            'label_groupe': p.groupe.nom if p.groupe else '?',
            'label_prof': p.professeur.nom_complet if p.professeur else '',
            'label_salle': p.salle.nom if p.salle else '',
            'couleur': p.groupe.couleur if p.groupe else '#185fa5',
            'a_conflit': p.a_conflit,
            'note_conflit': p.note_conflit
        })

    return render_template('grille/index.html',
        plages=plages, salles=salles, groupes=groupes, jours=JOURS,
        etiquettes=etiquettes, placements=placements_data,
        vue=vue, salle_id=salle_id)


def _to_int(v):
    if v is None or v == '':
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _verifier_conflits(groupe_id, professeur_id, salle_id, jour, plage_id, exclure_placement_id=None):
    """Retourne la liste des conflits détectés pour un placement."""
    conflits = []

    # Conversion en int (le navigateur envoie des strings, PostgreSQL exige des int)
    groupe_id = _to_int(groupe_id)
    professeur_id = _to_int(professeur_id)
    salle_id = _to_int(salle_id)
    plage_id = _to_int(plage_id)
    exclure_placement_id = _to_int(exclure_placement_id)

    plage = Plage.query.get(plage_id) if plage_id else None
    groupe = Groupe.query.get(groupe_id) if groupe_id else None

    # Placements existants sur le même créneau (jour + plage)
    q = Placement.query.filter_by(jour=jour, plage_id=plage_id, annee_scolaire=ANNEE_SCOLAIRE)
    if exclure_placement_id:
        q = q.filter(Placement.id != exclure_placement_id)
    autres = q.all()

    # 1. Salle déjà occupée
    if salle_id:
        for p in autres:
            if p.salle_id == salle_id:
                salle = Salle.query.get(salle_id)
                conflits.append(f"Salle « {salle.nom if salle else '?'} » déjà occupée à ce créneau.")
                break

    # 2. Prof déjà en cours ailleurs
    if professeur_id:
        for p in autres:
            if p.professeur_id == professeur_id:
                prof = Professeur.query.get(professeur_id)
                conflits.append(f"{prof.nom_complet if prof else 'Ce prof'} est déjà en cours à ce créneau.")
                break

    # 3. Prof indisponible (contrainte)
    if professeur_id:
        for c in Contrainte.query.filter_by(categorie='prof', professeur_id=professeur_id).all():
            if (c.jour is None or c.jour == jour) and (c.plage_id is None or c.plage_id == plage_id):
                conflits.append(f"Contrainte : ce prof est indisponible ({c.motif or 'blocage'}).")
                break

    # 4. Prof en congé (demi-jour)
    if professeur_id and plage:
        moment = plage.moment
        for conge in CongeProf.query.filter_by(professeur_id=professeur_id).all():
            dj = conge.demi_jour
            if dj and dj.jour == jour:
                if dj.moment == 'journee' or dj.moment == moment:
                    conflits.append(f"Ce prof a un demi-jour de congé ({dj.nom}).")
                    break

    # 5. Salle bloquée (contrainte)
    if salle_id:
        for c in Contrainte.query.filter_by(categorie='salle', salle_id=salle_id).all():
            if (c.jour is None or c.jour == jour) and (c.plage_id is None or c.plage_id == plage_id):
                conflits.append(f"Contrainte : cette salle est bloquée ({c.motif or 'blocage'}).")
                break

    # 6. Contrainte groupe
    if groupe_id:
        for c in Contrainte.query.filter_by(categorie='groupe', groupe_id=groupe_id).all():
            if (c.jour is None or c.jour == jour) and (c.plage_id is None or c.plage_id == plage_id):
                conflits.append(f"Contrainte : ce groupe est bloqué ({c.motif or 'blocage'}).")
                break

    # 7. Contrainte de placement début/fin de journée
    if groupe and groupe.placement_jour and plage:
        plages_ordre = [p.id for p in Plage.query.order_by(Plage.numero).all()]
        if plages_ordre:
            est_debut = plage.id == plages_ordre[0]
            est_fin = plage.id == plages_ordre[-1]
            est_debut_fin = est_debut or est_fin
            if groupe.placement_jour == 'debut_fin' and not est_debut_fin:
                conflits.append("Ce groupe doit être placé en début ou fin de journée.")
            elif groupe.placement_jour == 'pas_debut_fin' and est_debut_fin:
                conflits.append("Ce groupe ne peut PAS être en début ou fin de journée.")

    # 8. Vestiaires saturés (max 2 salles intérieures avec vestiaires partagés)
    if salle_id:
        salle = Salle.query.get(salle_id)
        if salle and salle.partage_vestiaires:
            count = 1
            for p in autres:
                if p.salle and p.salle.partage_vestiaires:
                    count += 1
            if count > 2:
                conflits.append("Vestiaires saturés : plus de 2 salles intérieures utilisées à ce créneau.")

    return conflits


@grille_bp.route('/api/verifier', methods=['POST'])
@login_required
def api_verifier():
    """Vérifie les conflits avant de placer (sans sauvegarder)."""
    data = request.get_json()
    conflits = _verifier_conflits(
        data.get('groupe_id'), data.get('professeur_id'), data.get('salle_id'),
        data.get('jour'), data.get('plage_id'),
        exclure_placement_id=data.get('placement_id')
    )
    return jsonify({'conflits': conflits})


@grille_bp.route('/api/placer', methods=['POST'])
@login_required
def api_placer():
    """Crée ou déplace un placement (sauvegarde auto)."""
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403

    data = request.get_json()
    placement_id = data.get('placement_id')

    conflits = _verifier_conflits(
        data.get('groupe_id'), data.get('professeur_id'), data.get('salle_id'),
        data.get('jour'), data.get('plage_id'),
        exclure_placement_id=placement_id
    )
    note = ' | '.join(conflits) if conflits else None

    if placement_id:
        p = Placement.query.get(placement_id)
        if not p:
            return jsonify({'error': 'Introuvable'}), 404
    else:
        p = Placement(annee_scolaire=ANNEE_SCOLAIRE)
        db.session.add(p)

    p.attribution_id = _to_int(data.get('attribution_id'))
    p.groupe_id = _to_int(data.get('groupe_id'))
    p.professeur_id = _to_int(data.get('professeur_id'))
    p.salle_id = _to_int(data.get('salle_id'))
    p.jour = data.get('jour')
    p.plage_id = _to_int(data.get('plage_id'))
    p.a_conflit = bool(conflits)
    p.note_conflit = note
    db.session.commit()

    return jsonify({
        'id': p.id,
        'a_conflit': p.a_conflit,
        'note_conflit': p.note_conflit,
        'label_salle': p.salle.nom if p.salle else ''
    })


@grille_bp.route('/api/supprimer/<int:placement_id>', methods=['POST'])
@login_required
def api_supprimer(placement_id):
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    p = Placement.query.get_or_404(placement_id)
    db.session.delete(p)
    db.session.commit()
    return jsonify({'ok': True})
