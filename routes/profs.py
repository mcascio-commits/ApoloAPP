from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Professeur, DemiJour, CongeProf
from functools import wraps

profs_bp = Blueprint('profs', __name__)


def horairiste_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.est_horairiste:
            flash('Accès réservé à l\'horairiste.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


@profs_bp.route('/detail/<int:id>')
@login_required
def detail(id):
    from models import Placement
    p = Professeur.query.get_or_404(id)
    # Périodes données par groupe (via attributions)
    details = []
    for a in p.attributions:
        nb_places = Placement.query.filter_by(professeur_id=p.id, groupe_id=a.groupe_id).count()
        details.append({
            'groupe': a.groupe,
            'type_cours': a.type_cours,
            'public': a.public,
            'heures': float(a.heures),
            'places': nb_places
        })
    # Accompagnements placés
    nb_acc_nat = Placement.query.filter_by(professeur_id=p.id, type_accompagnement='natation').count()
    nb_acc_esc = Placement.query.filter_by(professeur_id=p.id, type_accompagnement='escalade').count()
    return render_template('profs/detail.html', prof=p, details=details,
                           nb_acc_nat=nb_acc_nat, nb_acc_esc=nb_acc_esc)


@profs_bp.route('/')
@login_required
def liste():
    profs = Professeur.query.filter_by(actif=True).order_by(Professeur.nom).all()
    return render_template('profs/liste.html', profs=profs)


@profs_bp.route('/ajouter', methods=['GET', 'POST'])
@login_required
@horairiste_required
def ajouter():
    if request.method == 'POST':
        p = Professeur(
            nom=request.form['nom'].strip(),
            prenom=request.form['prenom'].strip(),
            email=request.form.get('email', '').strip() or None,
            nb_demi_jours_libres=int(request.form.get('nb_demi_jours_libres', 0) or 0),
            heures_accomp_natation=float(request.form.get('heures_accomp_natation', 0) or 0),
            heures_accomp_escalade=float(request.form.get('heures_accomp_escalade', 0) or 0)
        )
        db.session.add(p)
        db.session.commit()
        flash(f'{p.nom_complet} ajouté.', 'success')
        return redirect(url_for('profs.modifier', id=p.id))
    demi_jours = DemiJour.query.order_by(DemiJour.jour).all()
    return render_template('profs/form.html', prof=None, demi_jours=demi_jours)


@profs_bp.route('/modifier/<int:id>', methods=['GET', 'POST'])
@login_required
@horairiste_required
def modifier(id):
    p = Professeur.query.get_or_404(id)
    if request.method == 'POST':
        p.nom = request.form['nom'].strip()
        p.prenom = request.form['prenom'].strip()
        p.email = request.form.get('email', '').strip() or None
        p.nb_demi_jours_libres = int(request.form.get('nb_demi_jours_libres', 0) or 0)
        p.heures_accomp_natation = float(request.form.get('heures_accomp_natation', 0) or 0)
        p.heures_accomp_escalade = float(request.form.get('heures_accomp_escalade', 0) or 0)
        db.session.commit()
        flash(f'{p.nom_complet} mis à jour.', 'success')
        return redirect(url_for('profs.modifier', id=p.id))
    demi_jours = DemiJour.query.order_by(DemiJour.jour).all()
    return render_template('profs/form.html', prof=p, demi_jours=demi_jours)


@profs_bp.route('/supprimer/<int:id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer(id):
    p = Professeur.query.get_or_404(id)
    p.actif = False
    db.session.commit()
    flash(f'{p.nom_complet} désactivé.', 'success')
    return redirect(url_for('profs.liste'))


@profs_bp.route('/<int:prof_id>/conge/ajouter', methods=['POST'])
@login_required
@horairiste_required
def ajouter_conge(prof_id):
    dj_id = request.form.get('demi_jour_id')
    if dj_id:
        existe = CongeProf.query.filter_by(professeur_id=prof_id, demi_jour_id=int(dj_id)).first()
        if not existe:
            db.session.add(CongeProf(professeur_id=prof_id, demi_jour_id=int(dj_id)))
            db.session.commit()
            flash('Demi-jour de congé ajouté.', 'success')
        else:
            flash('Déjà attribué.', 'warning')
    return redirect(url_for('profs.modifier', id=prof_id))


@profs_bp.route('/conge/supprimer/<int:conge_id>', methods=['POST'])
@login_required
@horairiste_required
def supprimer_conge(conge_id):
    c = CongeProf.query.get_or_404(conge_id)
    prof_id = c.professeur_id
    db.session.delete(c)
    db.session.commit()
    flash('Congé retiré.', 'success')
    return redirect(url_for('profs.modifier', id=prof_id))
