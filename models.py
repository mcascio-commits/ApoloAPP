from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

ANNEE_SCOLAIRE = '2025-2026'


# ============================================================
# NIVEAUX / ANNÉES
# ============================================================

class Niveau(db.Model):
    __tablename__ = 'niveaux'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(50), nullable=False)
    heures_defaut = db.Column(db.Numeric(4, 1), default=2.0)
    ordre = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    groupes = db.relationship('Groupe', backref='niveau', lazy=True)

    def __repr__(self):
        return f'<Niveau {self.nom}>'


# ============================================================
# GROUPES + ATTRIBUTIONS
# ============================================================

class Groupe(db.Model):
    __tablename__ = 'groupes'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    niveau_id = db.Column(db.Integer, db.ForeignKey('niveaux.id'))
    classes_associees = db.Column(db.String(200))      # optionnel
    nb_periodes = db.Column(db.Integer, default=2)     # nb de périodes de gym à placer
    mixite = db.Column(db.String(10), default='mixte')
    nb_eleves = db.Column(db.Integer)
    placement_jour = db.Column(db.String(20))          # 'debut_fin' / 'pas_debut_fin' / None
    couleur = db.Column(db.String(7), default='#185fa5')
    actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    attributions = db.relationship('Attribution', backref='groupe', lazy=True,
                                   cascade='all, delete-orphan')

    @property
    def heures_attribuees(self):
        """Total d'heures attribuées via les profs."""
        return sum(float(a.heures) for a in self.attributions)

    def __repr__(self):
        return f'<Groupe {self.nom}>'


class Attribution(db.Model):
    """Un prof attribué à un groupe avec volume horaire et type de cours."""
    __tablename__ = 'attributions'
    id = db.Column(db.Integer, primary_key=True)
    groupe_id = db.Column(db.Integer, db.ForeignKey('groupes.id'), nullable=False)
    professeur_id = db.Column(db.Integer, db.ForeignKey('professeurs.id'), nullable=False)
    type_cours = db.Column(db.String(20))              # 'epf2', 'epg2'...
    heures = db.Column(db.Numeric(4, 1), default=2.0)
    public = db.Column(db.String(10))                  # 'filles' / 'garcons' / 'mixte'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    professeur = db.relationship('Professeur', backref='attributions')

    def __repr__(self):
        return f'<Attribution g={self.groupe_id} p={self.professeur_id}>'


# ============================================================
# PROFESSEURS
# ============================================================

class Professeur(db.Model):
    __tablename__ = 'professeurs'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150))
    nb_demi_jours_libres = db.Column(db.Integer, default=0)  # demi-jours de congé dûs
    heures_accomp_natation = db.Column(db.Numeric(4, 1), default=0)
    heures_accomp_escalade = db.Column(db.Numeric(4, 1), default=0)
    actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    contraintes = db.relationship('Contrainte', backref='professeur', lazy=True,
                                  cascade='all, delete-orphan',
                                  foreign_keys='Contrainte.professeur_id')
    conges = db.relationship('CongeProf', backref='professeur', lazy=True,
                             cascade='all, delete-orphan')

    @property
    def nom_complet(self):
        return f'{self.prenom} {self.nom}'

    @property
    def heures_attribuees(self):
        return sum(float(a.heures) for a in self.attributions)

    @property
    def nb_demi_jours_poses(self):
        return len(self.conges)

    def __repr__(self):
        return f'<Professeur {self.nom_complet}>'


# ============================================================
# SALLES (INFRASTRUCTURES)
# ============================================================

class Salle(db.Model):
    __tablename__ = 'salles'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(20), nullable=False, default='interieure')
    partage_vestiaires = db.Column(db.Boolean, default=False)  # compte dans le max 2 intérieurs
    capacite_eleves = db.Column(db.Integer)
    couleur = db.Column(db.String(7), default='#6b7280')
    actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    contraintes = db.relationship('Contrainte', backref='salle', lazy=True,
                                  cascade='all, delete-orphan',
                                  foreign_keys='Contrainte.salle_id')

    def __repr__(self):
        return f'<Salle {self.nom}>'


# ============================================================
# CONFIGURATION HORAIRE (PLAGES + DEMI-JOURS)
# ============================================================

class Plage(db.Model):
    """Plage horaire paramétrable : P1 = 8h15-9h05..."""
    __tablename__ = 'plages'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.Integer, nullable=False)
    label = db.Column(db.String(20))
    heure_debut = db.Column(db.Time, nullable=False)
    heure_fin = db.Column(db.Time, nullable=False)
    moment = db.Column(db.String(20))                  # 'matin' / 'apres_midi'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def label_complet(self):
        return f'{self.label} ({self.heure_debut.strftime("%Hh%M")}–{self.heure_fin.strftime("%Hh%M")})'

    def __repr__(self):
        return f'<Plage {self.label}>'


class DemiJour(db.Model):
    """Définition d'un demi-jour pour les congés profs."""
    __tablename__ = 'demi_jours'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(50), nullable=False)
    jour = db.Column(db.String(10), nullable=False)
    moment = db.Column(db.String(20), nullable=False)  # 'matin' / 'apres_midi' / 'journee'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<DemiJour {self.nom}>'


class CongeProf(db.Model):
    __tablename__ = 'conges_profs'
    id = db.Column(db.Integer, primary_key=True)
    professeur_id = db.Column(db.Integer, db.ForeignKey('professeurs.id'), nullable=False)
    demi_jour_id = db.Column(db.Integer, db.ForeignKey('demi_jours.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    demi_jour = db.relationship('DemiJour', backref='conges')


# ============================================================
# CONTRAINTES (blocages profs / salles / groupes)
# ============================================================

class Contrainte(db.Model):
    """Blocage : un prof, une salle ou un groupe indisponible sur jour+plage."""
    __tablename__ = 'contraintes'
    id = db.Column(db.Integer, primary_key=True)
    categorie = db.Column(db.String(20), nullable=False)  # 'prof' / 'salle' / 'groupe'
    professeur_id = db.Column(db.Integer, db.ForeignKey('professeurs.id'))
    salle_id = db.Column(db.Integer, db.ForeignKey('salles.id'))
    groupe_id = db.Column(db.Integer, db.ForeignKey('groupes.id'))
    jour = db.Column(db.String(10))                    # None = tous les jours
    plage_id = db.Column(db.Integer, db.ForeignKey('plages.id'))  # None = toute la journée
    motif = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plage = db.relationship('Plage', backref='contraintes')
    groupe = db.relationship('Groupe', backref='contraintes')

    def __repr__(self):
        return f'<Contrainte {self.categorie}>'


# ============================================================
# PLACEMENTS (étiquettes posées sur la grille)
# ============================================================

class Placement(db.Model):
    """Une étiquette (groupe + prof) placée sur la grille à jour+plage+salle."""
    __tablename__ = 'placements'
    id = db.Column(db.Integer, primary_key=True)
    attribution_id = db.Column(db.Integer, db.ForeignKey('attributions.id'))  # le cours (groupe+prof)
    groupe_id = db.Column(db.Integer, db.ForeignKey('groupes.id'))
    professeur_id = db.Column(db.Integer, db.ForeignKey('professeurs.id'))
    salle_id = db.Column(db.Integer, db.ForeignKey('salles.id'))
    jour = db.Column(db.String(10), nullable=False)
    plage_id = db.Column(db.Integer, db.ForeignKey('plages.id'), nullable=False)
    a_conflit = db.Column(db.Boolean, default=False)   # placé malgré une alerte
    note_conflit = db.Column(db.Text)
    type_accompagnement = db.Column(db.String(20))     # 'natation' / 'escalade' / None (cours normal)
    bloc_uid = db.Column(db.String(40))                # identifiant partagé par les placements d'un même groupe/créneau
    annee_scolaire = db.Column(db.String(9), default=ANNEE_SCOLAIRE)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    attribution = db.relationship('Attribution', backref='placements')
    groupe = db.relationship('Groupe', backref='placements')
    professeur = db.relationship('Professeur', backref='placements')
    salle = db.relationship('Salle', backref='placements')
    plage = db.relationship('Plage', backref='placements')

    def __repr__(self):
        return f'<Placement g={self.groupe_id} {self.jour} plage={self.plage_id}>'


# ============================================================
# UTILISATEURS
# ============================================================

class Periode(db.Model):
    """Periode de l annee scolaire (rotation salles/accompagnateurs)."""
    __tablename__ = 'periodes'
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.Integer, nullable=False)
    nom = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Periode {self.numero}>'


class PlacementPeriode(db.Model):
    """Override de salle/accompagnateur pour un placement sur une periode donnee."""
    __tablename__ = 'placements_periodes'
    id = db.Column(db.Integer, primary_key=True)
    placement_id = db.Column(db.Integer, db.ForeignKey('placements.id'), nullable=False)
    periode_id = db.Column(db.Integer, db.ForeignKey('periodes.id'), nullable=False)
    salle_id = db.Column(db.Integer, db.ForeignKey('salles.id'))
    professeur_accompagnant_id = db.Column(db.Integer, db.ForeignKey('professeurs.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    placement = db.relationship('Placement', backref='overrides_periodes')
    periode = db.relationship('Periode')
    salle = db.relationship('Salle')
    accompagnant = db.relationship('Professeur')


class Config(db.Model):
    """Configuration globale cle-valeur."""
    __tablename__ = 'config'
    id = db.Column(db.Integer, primary_key=True)
    cle = db.Column(db.String(50), unique=True, nullable=False)
    valeur = db.Column(db.String(200))


class Utilisateur(db.Model, UserMixin):
    __tablename__ = 'utilisateurs'
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='consultation')
    actif = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.mot_de_passe_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.mot_de_passe_hash, password)

    @property
    def est_horairiste(self):
        return self.role == 'horairiste'

    def __repr__(self):
        return f'<Utilisateur {self.email}>'
