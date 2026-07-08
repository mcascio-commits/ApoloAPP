from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from models import (db, Periode, Placement, PlacementPeriode, Salle, Professeur,
                    Plage, Config, ANNEE_SCOLAIRE)
from functools import wraps

periodes_bp = Blueprint('periodes', __name__)

JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi']


def _to_int(v):
    if v in (None, ''):
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


@periodes_bp.route('/')
@login_required
def index():
    periode_id = request.args.get('periode_id', type=int)
    periodes = Periode.query.order_by(Periode.numero).all()
    if not periode_id and periodes:
        periode_id = periodes[0].id
    periode = Periode.query.get(periode_id) if periode_id else None

    plages = Plage.query.order_by(Plage.numero).all()
    salles = Salle.query.filter_by(actif=True).order_by(Salle.nom).all()
    profs = Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all()

    # Placements de base (cours normaux, avec un groupe et un prof)
    placements = Placement.query.filter_by(
        annee_scolaire=ANNEE_SCOLAIRE, type_accompagnement=None
    ).filter(Placement.groupe_id.isnot(None)).all()

    # Overrides existants pour cette période
    overrides = {}
    if periode_id:
        for o in PlacementPeriode.query.filter_by(periode_id=periode_id).all():
            overrides[o.placement_id] = o

    lignes = []
    for p in placements:
        ov = overrides.get(p.id)
        salle_eff = ov.salle if (ov and ov.salle_id) else p.salle
        acc_eff = ov.accompagnant if (ov and ov.professeur_accompagnant_id) else None
        lignes.append({
            'placement_id': p.id,
            'groupe': p.groupe.nom if p.groupe else '?',
            'prof': p.professeur.nom_complet if p.professeur else '',
            'jour': p.jour,
            'plage': p.plage.label if p.plage else '',
            'plage_num': p.plage.numero if p.plage else 0,
            'salle_base': p.salle.nom if p.salle else '—',
            'salle_eff_id': salle_eff.id if salle_eff else None,
            'salle_eff_nom': salle_eff.nom if salle_eff else '—',
            'acc_id': acc_eff.id if acc_eff else None,
            'a_override': ov is not None
        })
    lignes.sort(key=lambda x: (x['plage_num'], x['jour']))

    return render_template('periodes/index.html',
        periodes=periodes, periode=periode, periode_id=periode_id,
        salles=salles, profs=profs, lignes=lignes)


@periodes_bp.route('/api/set', methods=['POST'])
@login_required
def api_set():
    if not current_user.est_horairiste:
        return jsonify({'error': 'Accès refusé'}), 403
    data = request.get_json()
    placement_id = _to_int(data.get('placement_id'))
    periode_id = _to_int(data.get('periode_id'))
    salle_id = _to_int(data.get('salle_id'))
    acc_id = _to_int(data.get('accompagnant_id'))

    ov = PlacementPeriode.query.filter_by(
        placement_id=placement_id, periode_id=periode_id).first()
    if not ov:
        ov = PlacementPeriode(placement_id=placement_id, periode_id=periode_id)
        db.session.add(ov)
    ov.salle_id = salle_id
    ov.professeur_accompagnant_id = acc_id
    db.session.commit()
    return jsonify({'ok': True})


@periodes_bp.route('/config', methods=['POST'])
@login_required
def config_nb():
    if not current_user.est_horairiste:
        flash('Accès réservé.', 'danger')
        return redirect(url_for('periodes.index'))
    nb = _to_int(request.form.get('nb_periodes')) or 5
    nb = max(1, min(nb, 12))

    actuelles = Periode.query.order_by(Periode.numero).all()
    n_act = len(actuelles)
    if nb > n_act:
        for i in range(n_act + 1, nb + 1):
            db.session.add(Periode(numero=i, nom=f'Période {i}'))
    elif nb < n_act:
        for p in actuelles[nb:]:
            PlacementPeriode.query.filter_by(periode_id=p.id).delete()
            db.session.delete(p)

    cfg = Config.query.filter_by(cle='nb_periodes').first()
    if cfg:
        cfg.valeur = str(nb)
    else:
        db.session.add(Config(cle='nb_periodes', valeur=str(nb)))
    db.session.commit()
    flash(f'{nb} périodes configurées.', 'success')
    return redirect(url_for('periodes.index'))
