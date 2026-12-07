from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from rich.console import Console
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

import epicevents
from crm import auth, views
from crm.models import Base, Client, Collaborateur, Contrat, Evenement, Role
from crm.passwords import hacher_mot_de_passe
from tests.donnees import MOT_DE_PASSE

SECRET_DE_TEST = "secret-de-test-uniquement-pour-pytest-0123456789"
EMPREINTE = hacher_mot_de_passe(MOT_DE_PASSE)


@pytest.fixture(autouse=True)
def environnement_isole(monkeypatch, tmp_path):
    """Remplace le secret JWT et le fichier jeton, pour chaque test"""
    monkeypatch.setenv("JWT_SECRET", SECRET_DE_TEST)
    monkeypatch.setattr(auth, "FICHIER_JETON", tmp_path / "jeton")


@pytest.fixture
def session():
    """Session sur une base vide qui contient seulement les trois rôles"""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([Role(nom=nom) for nom in ("commercial", "support", "gestion")])
        session.commit()
        yield session
    engine.dispose()


@pytest.fixture
def equipe(session, monkeypatch):
    """Données partagées par les tests des commandes et du menu."""
    monkeypatch.setattr(
        epicevents, "SessionLocal", sessionmaker(bind=session.get_bind())
    )
    monkeypatch.setattr(views, "console", Console(width=200))
    roles = {role.nom: role for role in session.scalars(select(Role))}

    def employe(nom, role):
        return Collaborateur(
            numero_employe=nom.upper(),
            nom=nom,
            email=f"{nom}@test.fr",
            mot_de_passe_hache=EMPREINTE,
            role=roles[role],
        )

    gestion = employe("gestion", "gestion")
    bill = employe("bill", "commercial")
    kate = employe("kate", "support")
    kevin = Client(nom_complet="Kevin Casey", email="kevin@test.fr", commercial=bill)
    contrat = Contrat(
        client=kevin,
        montant_total=Decimal("1000"),
        montant_restant=Decimal("1000"),
        signe=True,
    )
    en_attente = Contrat(
        client=kevin,
        montant_total=Decimal("2000"),
        montant_restant=Decimal("2000"),
        signe=False,
    )
    fete = Evenement(
        nom="Fête",
        contrat=Contrat(
            client=kevin,
            montant_total=Decimal("3000"),
            montant_restant=Decimal("0"),
            signe=True,
        ),
        support=None,
        date_debut=datetime(2027, 1, 1, 20),
        date_fin=datetime(2027, 1, 2, 2),
        lieu="Bordeaux",
        participants=50,
    )
    session.add_all([gestion, bill, kate, contrat, en_attente, fete])
    session.commit()
    return SimpleNamespace(
        gestion=gestion,
        bill=bill,
        kate=kate,
        kevin=kevin,
        contrat=contrat,
        en_attente=en_attente,
        fete=fete,
    )
