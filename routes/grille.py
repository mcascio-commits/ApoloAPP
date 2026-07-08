from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from models import (db, Groupe, Professeur, Salle, Plage, Placement,
                    Attribution, Contrainte, CongeProf, DemiJour, ANNEE_SCOLAIRE)

grille_bp = Blueprint('grille', __name__)

JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi']


@grille_bp.route('/')
@login_required
def index():
    from models import Niveau
    vue = request.args.get('vue', 'ecole')        # ecole / salle_detail
    plages = Plage.query.order_by(Plage.numero).all()
    salles = Salle.query.filter_by(actif=True).order_by(Salle.nom).all()
    groupes = Groupe.query.filter_by(actif=True).order_by(Groupe.nom).all()
    niveaux = Niveau.query.order_by(Niveau.ordre).all()

    # --- Étiquettes : UNE par groupe (multi-profs) ---
    categories = {}
    for g in groupes:
        cat = g.niveau.nom if g.niveau else 'Sans niveau'
        categories.setdefault(cat, [])
        # créneaux déjà placés pour ce groupe (distinct jour+plage)
        placs = Placement.query.filter_by(groupe_id=g.id, type_accompagnement=None).all()
        creneaux_places = len(set((p.jour, p.plage_id) for p in placs))
        complet = creneaux_places >= g.nb_periodes
        profs = [{'attribution_id': a.id, 'professeur_id': a.professeur_id,
                  'nom': a.professeur.nom_complet, 'type_cours': a.type_cours,
                  'public': a.public} for a in g.attributions]
        categories[cat].append({
            'type': 'groupe', 'groupe_id': g.id,
            'label_groupe': g.nom,
            'label_profs': ', '.join(p['nom'] for p in profs) if profs else '(sans prof)',
            'profs': profs, 'couleur': g.couleur,
            'nb_periodes': g.nb_periodes, 'places': creneaux_places,
            'complet': complet, 'niveau_id': g.niveau_id or 0
        })

    # Accompagnement
    accomp = []
    for p in Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all():
        if float(p.heures_accomp_natation) > 0:
            nb = Placement.query.filter_by(professeur_id=p.id, type_accompagnement='natation').count()
            accomp.append({'type': 'accompagnement', 'groupe_id': None,
                'label_groupe': '🏊 Natation', 'label_profs': p.nom_complet,
                'profs': [{'professeur_id': p.id, 'nom': p.nom_complet}],
                'couleur': '#0891b2', 'nb_periodes': float(p.heures_accomp_natation),
                'places': nb, 'complet': nb >= float(p.heures_accomp_natation),
                'type_accompagnement': 'natation', 'professeur_id': p.id, 'niveau_id': -1})
        if float(p.heures_accomp_escalade) > 0:
            nb = Placement.query.filter_by(professeur_id=p.id, type_accompagnement='escalade').count()
            accomp.append({'type': 'accompagnement', 'groupe_id': None,
                'label_groupe': '🧗 Escalade', 'label_profs': p.nom_complet,
                'profs': [{'professeur_id': p.id, 'nom': p.nom_complet}],
                'couleur': '#ea580c', 'nb_periodes': float(p.heures_accomp_escalade),
                'places': nb, 'complet': nb >= float(p.heures_accomp_escalade),
                'type_accompagnement': 'escalade', 'professeur_id': p.id, 'niveau_id': -1})
    if accomp:
        categories['Accompagnement'] = accomp

    niveaux_ordre = {n.nom: n.ordre for n in niveaux}
    def cat_key(nom):
        if nom == 'Accompagnement':
            return (9999, nom)
        return (niveaux_ordre.get(nom, 998), nom)
    categories_ordonnees = [(k, categories[k]) for k in sorted(categories.keys(), key=cat_key)]

    # --- Placements existants ---
    placements = Placement.query.filter_by(annee_scolaire=ANNEE_SCOLAIRE).all()
    placements_data = []
    for p in placements:
        placements_data.append({
            'id': p.id, 'jour': p.jour, 'plage_id': p.plage_id, 'salle_id': p.salle_id,
            'groupe_id': p.groupe_id, 'professeur_id': p.professeur_id,
            'bloc_uid': p.bloc_uid,
            'niveau_id': (p.groupe.niveau_id or 0) if p.groupe else -1,
            'label_groupe': (p.groupe.nom if p.groupe else (
                '🏊 Natation' if p.type_accompagnement == 'natation' else
                '🧗 Escalade' if p.type_accompagnement == 'escalade' else '?')),
            'label_prof': p.professeur.nom_complet if p.professeur else '',
            'label_salle': p.salle.nom if p.salle else '',
            'salle_couleur': p.salle.couleur if p.salle else '#9ca3af',
            'couleur': p.groupe.couleur if p.groupe else (
                '#0891b2' if p.type_accompagnement == 'natation' else
                '#ea580c' if p.type_accompagnement == 'escalade' else '#185fa5'),
            'a_conflit': p.a_conflit, 'note_conflit': p.note_conflit,
            'type_accompagnement': p.type_accompagnement
        })

    # --- Disponibilité piscine par créneau (jour+plage) ---
    piscines = [s for s in salles if s.type == 'piscine']
    dispo_piscine = {}   # "jour_plageid" -> nb piscines dispo
    for jour in JOURS:
        for plage in plages:
            libres = 0
            for pisc in piscines:
                occupee = Placement.query.filter_by(
                    salle_id=pisc.id, jour=jour, plage_id=plage.id,
                    annee_scolaire=ANNEE_SCOLAIRE).first()
                bloquee = Contrainte.query.filter_by(
                    categorie='salle', salle_id=pisc.id).filter(
                    ((Contrainte.jour == jour) | (Contrainte.jour.is_(None))),
                    ((Contrainte.plage_id == plage.id) | (Contrainte.plage_id.is_(None)))
                ).first()
                if not occupee and not bloquee:
                    libres += 1
            dispo_piscine[f'{jour}_{plage.id}'] = libres

    return render_template('grille/index.html',
        plages=plages, salles=salles, groupes=groupes, jours=JOURS,
        niveaux=niveaux, categories=categories_ordonnees, placements=placements_data,
        dispo_piscine=dispo_piscine, vue=vue)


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
    p.type_accompagnement = data.get('type_accompagnement') or None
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


@grille_bp.route('/api/placer-groupe', methods=['POST'])
@login_required
def api_placer_groupe():
    """Place un groupe entier : un placement par prof, salles individuelles, bloc_uid partagé."""
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    import uuid
    data = request.get_json()
    groupe_id = _to_int(data.get('groupe_id'))
    jour = data.get('jour')
    plage_id = _to_int(data.get('plage_id'))
    type_accompagnement = data.get('type_accompagnement') or None
    # profs = liste de {professeur_id, salle_id}
    profs = data.get('profs', [])

    bloc_uid = uuid.uuid4().hex
    resultats = []
    all_conflits = []

    if type_accompagnement:
        # accompagnement : un seul placement, pas de salle
        prof_id = _to_int(data.get('professeur_id'))
        conflits = _verifier_conflits(None, prof_id, None, jour, plage_id)
        p = Placement(annee_scolaire=ANNEE_SCOLAIRE, jour=jour, plage_id=plage_id,
                      professeur_id=prof_id, type_accompagnement=type_accompagnement,
                      bloc_uid=bloc_uid, a_conflit=bool(conflits),
                      note_conflit=' | '.join(conflits) if conflits else None)
        db.session.add(p)
        all_conflits += conflits
    elif not profs:
        # groupe sans prof
        conflits = _verifier_conflits(groupe_id, None, None, jour, plage_id)
        p = Placement(annee_scolaire=ANNEE_SCOLAIRE, jour=jour, plage_id=plage_id,
                      groupe_id=groupe_id, bloc_uid=bloc_uid, a_conflit=bool(conflits),
                      note_conflit=' | '.join(conflits) if conflits else None)
        db.session.add(p)
        all_conflits += conflits
    else:
        for item in profs:
            prof_id = _to_int(item.get('professeur_id'))
            salle_id = _to_int(item.get('salle_id'))
            conflits = _verifier_conflits(groupe_id, prof_id, salle_id, jour, plage_id)
            all_conflits += conflits
            p = Placement(annee_scolaire=ANNEE_SCOLAIRE, jour=jour, plage_id=plage_id,
                          groupe_id=groupe_id, professeur_id=prof_id, salle_id=salle_id,
                          bloc_uid=bloc_uid, a_conflit=bool(conflits),
                          note_conflit=' | '.join(conflits) if conflits else None)
            db.session.add(p)

    db.session.commit()
    return jsonify({'bloc_uid': bloc_uid, 'conflits': all_conflits})


@grille_bp.route('/api/verifier-groupe', methods=['POST'])
@login_required
def api_verifier_groupe():
    """Vérifie les conflits pour tout un bloc groupe avant placement."""
    data = request.get_json()
    groupe_id = _to_int(data.get('groupe_id'))
    jour = data.get('jour')
    plage_id = _to_int(data.get('plage_id'))
    type_accompagnement = data.get('type_accompagnement') or None
    profs = data.get('profs', [])
    conflits = []
    if type_accompagnement:
        conflits = _verifier_conflits(None, _to_int(data.get('professeur_id')), None, jour, plage_id)
    elif not profs:
        conflits = _verifier_conflits(groupe_id, None, None, jour, plage_id)
    else:
        for item in profs:
            conflits += _verifier_conflits(groupe_id, _to_int(item.get('professeur_id')),
                                           _to_int(item.get('salle_id')), jour, plage_id)
    # dédoublonner
    conflits = list(dict.fromkeys(conflits))
    return jsonify({'conflits': conflits})


@grille_bp.route('/api/supprimer-bloc', methods=['POST'])
@login_required
def api_supprimer_bloc():
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    data = request.get_json()
    bloc_uid = data.get('bloc_uid')
    if bloc_uid:
        Placement.query.filter_by(bloc_uid=bloc_uid).delete()
        db.session.commit()
    return jsonify({'ok': True})


@grille_bp.route('/api/deplacer-bloc', methods=['POST'])
@login_required
def api_deplacer_bloc():
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    data = request.get_json()
    bloc_uid = data.get('bloc_uid')
    jour = data.get('jour')
    plage_id = _to_int(data.get('plage_id'))
    for p in Placement.query.filter_by(bloc_uid=bloc_uid).all():
        p.jour = jour
        p.plage_id = plage_id
        conflits = _verifier_conflits(p.groupe_id, p.professeur_id, p.salle_id, jour, plage_id,
                                      exclure_placement_id=p.id)
        p.a_conflit = bool(conflits)
        p.note_conflit = ' | '.join(conflits) if conflits else None
    db.session.commit()
    return jsonify({'ok': True})


@grille_bp.route('/api/set-salle', methods=['POST'])
@login_required
def api_set_salle():
    """Attribue une salle à un placement (vue par salle : dépôt sur une ligne)."""
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    data = request.get_json()
    pid = _to_int(data.get('placement_id'))
    salle_id = _to_int(data.get('salle_id'))
    p = Placement.query.get_or_404(pid)
    p.salle_id = salle_id
    conflits = _verifier_conflits(p.groupe_id, p.professeur_id, salle_id, p.jour, p.plage_id,
                                  exclure_placement_id=p.id)
    p.a_conflit = bool(conflits)
    p.note_conflit = ' | '.join(conflits) if conflits else None
    db.session.commit()
    return jsonify({'ok': True, 'a_conflit': p.a_conflit})
