import os
from flask import Flask, redirect, url_for
from flask_login import LoginManager
from dotenv import load_dotenv
from models import db, Utilisateur

load_dotenv()


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

    db_url = os.environ.get('DATABASE_URL', '').replace(
        'postgres://', 'postgresql+pg8000://'
    ).replace(
        'postgresql://', 'postgresql+pg8000://'
    )
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Veuillez vous connecter.'

    @login_manager.user_loader
    def load_user(user_id):
        return Utilisateur.query.get(int(user_id))

    from routes.auth import auth_bp
    from routes.dashboard import dashboard_bp
    from routes.groupes import groupes_bp
    from routes.profs import profs_bp
    from routes.salles import salles_bp
    from routes.niveaux import niveaux_bp
    from routes.config import config_bp
    from routes.grille import grille_bp
    from routes.contraintes import contraintes_bp
    from routes.recap import recap_bp
    from routes.export import export_bp
    from routes.users import users_bp
    from routes.periodes import periodes_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(groupes_bp, url_prefix='/groupes')
    app.register_blueprint(profs_bp, url_prefix='/profs')
    app.register_blueprint(salles_bp, url_prefix='/salles')
    app.register_blueprint(niveaux_bp, url_prefix='/niveaux')
    app.register_blueprint(config_bp, url_prefix='/config')
    app.register_blueprint(grille_bp, url_prefix='/grille')
    app.register_blueprint(contraintes_bp, url_prefix='/contraintes')
    app.register_blueprint(recap_bp, url_prefix='/recap')
    app.register_blueprint(export_bp, url_prefix='/export')
    app.register_blueprint(users_bp, url_prefix='/utilisateurs')
    app.register_blueprint(periodes_bp, url_prefix='/periodes')

    @app.route('/')
    def index():
        return redirect(url_for('dashboard.index'))

    @app.route('/init-admin')
    def init_admin():
        from flask import request, render_template, redirect, flash
        if Utilisateur.query.count() > 0:
            return redirect(url_for('auth.login'))
        return redirect(url_for('auth.init_admin'))

    return app


app = create_app()


def _init_donnees_base():
    """Insère les plages horaires + demi-jours + niveaux par défaut si vide."""
    from models import Plage, DemiJour, Niveau, Salle
    from datetime import time as dtime

    if Plage.query.count() == 0:
        plages = [
            (1, 'P1', dtime(8, 15),  dtime(9, 5),   'matin'),
            (2, 'P2', dtime(9, 5),   dtime(9, 55),  'matin'),
            (3, 'P3', dtime(10, 10), dtime(11, 0),  'matin'),
            (4, 'P4', dtime(11, 0),  dtime(11, 50), 'matin'),
            (5, 'P5', dtime(12, 50), dtime(13, 40), 'apres_midi'),
            (6, 'P6', dtime(13, 40), dtime(14, 30), 'apres_midi'),
            (7, 'P7', dtime(14, 45), dtime(15, 35), 'apres_midi'),
            (8, 'P8', dtime(15, 35), dtime(16, 25), 'apres_midi'),
        ]
        for num, label, hd, hf, moment in plages:
            db.session.add(Plage(numero=num, label=label, heure_debut=hd, heure_fin=hf, moment=moment))

    if DemiJour.query.count() == 0:
        jours = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi']
        for jour in jours:
            if jour == 'mercredi':
                db.session.add(DemiJour(nom='Mercredi (journée)', jour=jour, moment='journee'))
            else:
                db.session.add(DemiJour(nom=f'{jour.capitalize()} matin', jour=jour, moment='matin'))
                db.session.add(DemiJour(nom=f'{jour.capitalize()} après-midi', jour=jour, moment='apres_midi'))

    if Niveau.query.count() == 0:
        niveaux = [('1re année', 3.0, 1), ('2e année', 3.0, 2), ('3e année', 2.0, 3),
                   ('4e année', 2.0, 4), ('5e année', 2.0, 5), ('6e année', 2.0, 6)]
        for nom, h, ordre in niveaux:
            db.session.add(Niveau(nom=nom, heures_defaut=h, ordre=ordre))

    if Salle.query.count() == 0:
        salles = [
            ('Gym 1', 'interieure', True, '#185fa5'),
            ('Gym 2', 'interieure', True, '#2563eb'),
            ('Salle expression', 'interieure', True, '#7c3aed'),
            ('Piscine Ceria A', 'piscine', False, '#0891b2'),
            ('Piscine Molenbeek', 'piscine', False, '#0e7490'),
            ('Salle escalade', 'escalade', False, '#ea580c'),
            ('F-1', 'interieure', False, '#65a30d'),
            ('Extérieur / Parc', 'exterieure', False, '#16a34a'),
        ]
        for nom, type_, vest, couleur in salles:
            db.session.add(Salle(nom=nom, type=type_, partage_vestiaires=vest, couleur=couleur))

    from models import Periode, Config
    if Periode.query.count() == 0:
        for i in range(1, 6):
            db.session.add(Periode(numero=i, nom=f'Période {i}'))
    if Config.query.filter_by(cle='nb_periodes').first() is None:
        db.session.add(Config(cle='nb_periodes', valeur='5'))

    db.session.commit()
    print('✓ Données de base initialisées')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        _init_donnees_base()
    app.run(debug=True, port=int(os.environ.get('PORT', 5000)))
