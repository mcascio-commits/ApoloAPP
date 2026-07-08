from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Groupe, Attribution, Niveau, Professeur
from functools import wraps

groupes_bp = Blueprint('groupes', __name__)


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


@groupes_bp.route('/')
@login_required
def liste():
    groupes = Groupe.query.filter_by(actif=True).order_by(Groupe.nom).all()
    return render_template('groupes/liste.html', groupes=groupes)


@groupes_bp.route('/ajouter', methods=['GET', 'POST'])
@login_required
@horairiste_required
def ajouter():
    niveaux = Niveau.query.order_by(Niveau.ordre).all()
    profs = Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all()
    if request.method == 'POST':
        g = Groupe(
            nom=request.form['nom'].strip(),
            niveau_id=_int_or_none(request.form.get('niveau_id')),
            classes_associees=request.form.get('classes_associees', '').strip() or None,
            nb_periodes=_int_or_none(request.form.get('nb_periodes')) or 2,
            mixite=request.form.get('mixite', 'mixte'),
            nb_eleves=_int_or_none(request.form.get('nb_eleves')),
            placement_jour=request.form.get('placement_jour') or None,
            couleur=request.form.get('couleur', '#185fa5')
        )
        db.session.add(g)
        db.session.commit()
        flash(f'Groupe {g.nom} créé. Ajoutez les profs.', 'success')
        return redirect(url_for('groupes.modifier', id=g.id))
    return render_template('groupes/form.html', groupe=None, niveaux=niveaux, profs=profs)


@groupes_bp.route('/modifier/<int:id>', methods=['GET', 'POST'])
@login_required
@horairiste_required
def modifier(id):
    g = Groupe.query.get_or_404(id)
    niveaux = Niveau.query.order_by(Niveau.ordre).all()
    profs = Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all()
    if request.method == 'POST':
        g.nom = request.form['nom'].strip()
        g.niveau_id = _int_or_none(request.form.get('niveau_id'))
        g.classes_associees = request.form.get('classes_associees', '').strip() or None
        g.nb_periodes = _int_or_none(request.form.get('nb_periodes')) or 2
        g.mixite = request.form.get('mixite', 'mixte')
        g.nb_eleves = _int_or_none(request.form.get('nb_eleves'))
        g.placement_jour = request.form.get('placement_jour') or None
        g.couleur = request.form.get('couleur', '#185fa5')
        db.session.commit()
        flash(f'Groupe {g.nom} mis à jour.', 'success')
        return redirect(url_for('groupes.modifier', id=g.id))
    return render_template('groupes/form.html', groupe=g, niveaux=niveaux, profs=profs)


@groupes_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer(id):
    g = Groupe.query.get_or_404(id)
    g.actif = False
    db.session.commit()
    flash(f'Groupe {g.nom} désactivé.', 'success')
    return redirect(url_for('groupes.liste'))


@groupes_bp.route('/<int:groupe_id>/prof/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter_prof(groupe_id):
    prof_id = _int_or_none(request.form.get('professeur_id'))
    if not prof_id:
        flash('Sélectionnez un prof.', 'danger')
        return redirect(url_for('groupes.modifier', id=groupe_id))
    db.session.add(Attribution(
        groupe_id=groupe_id,
        professeur_id=prof_id,
        type_cours=request.form.get('type_cours', '').strip() or None,
        heures=float(request.form.get('heures', 2) or 2),
        public=request.form.get('public') or None
    ))
    db.session.commit()
    flash('Prof ajouté au groupe.', 'success')
    return redirect(url_for('groupes.modifier', id=groupe_id))


@groupes_bp.route('/prof/supprimer/<int:attr_id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer_prof(attr_id):
    a = Attribution.query.get_or_404(attr_id)
    gid = a.groupe_id
    db.session.delete(a)
    db.session.commit()
    flash('Prof retiré.', 'success')
    return redirect(url_for('groupes.modifier', id=gid))
