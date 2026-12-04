"""Tests des commandes en ligne de commande (CliRunner)"""

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from click.testing import CliRunner
from rich.console import Console
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import epicevents
from crm import auth, views
from crm.models import Client, Collaborateur, Contrat, Evenement, Role
from crm.passwords import hacher_mot_de_passe
from tests.donnees import MOT_DE_PASSE

EMPREINTE = hacher_mot_de_passe(MOT_DE_PASSE)


@pytest.fixture
def equipe(session, monkeypatch):
    """Branche les commandes sur la base de test avec trois collaborateurs"""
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


def lancer(*arguments, saisie=None, connecte=None):
    """Lance une commande ; `connecte` simule un login préalable."""
    if connecte is not None:
        auth.enregistrer_jeton(auth.creer_jeton(connecte))
    return CliRunner().invoke(epicevents.cli, list(arguments), input=saisie)


# Connexion


def test_login_ouvre_une_session(equipe):
    resultat = lancer("login", "--email", "bill@test.fr", saisie=f"{MOT_DE_PASSE}\n")
    assert resultat.exit_code == 0
    assert "Connecté : bill (commercial)" in resultat.output


def test_login_refuse_un_mauvais_mot_de_passe(equipe):
    resultat = lancer(
        "login", "--email", "bill@test.fr", saisie="mauvais-mot-de-passe\n"
    )
    assert resultat.exit_code == 1
    assert not auth.FICHIER_JETON.exists()


def test_whoami_sans_connexion_est_refuse(equipe):
    resultat = lancer("whoami")
    assert resultat.exit_code == 1
    assert "pas connecté" in resultat.output


def test_whoami_affiche_l_utilisateur(equipe):
    resultat = lancer("whoami", connecte=equipe.kate)
    assert "kate (support)" in resultat.output


def test_logout_supprime_le_jeton(equipe):
    resultat = lancer("logout", connecte=equipe.bill)
    assert "Déconnecté" in resultat.output
    assert not auth.FICHIER_JETON.exists()


# Clients


def test_clients_list_affiche_les_clients(equipe):
    resultat = lancer("clients", "list", connecte=equipe.kate)
    assert resultat.exit_code == 0
    assert "Kevin Casey" in resultat.output


def test_un_commercial_cree_un_client(equipe, session):
    resultat = lancer(
        "clients",
        "create",
        connecte=equipe.bill,
        saisie="John Ouick\njohn@test.fr\n\n\n",
    )
    assert resultat.exit_code == 0
    client = session.scalars(select(Client).where(Client.email == "john@test.fr")).one()
    assert client.commercial_id == equipe.bill.id


def test_un_support_ne_cree_pas_de_client(equipe):
    resultat = lancer("clients", "create", connecte=equipe.kate)
    assert resultat.exit_code == 1
    assert "droit" in resultat.output


def test_un_commercial_modifie_son_client(equipe, session):
    resultat = lancer(
        "clients",
        "update",
        str(equipe.kevin.id),
        "--entreprise",
        "Cool Startup",
        connecte=equipe.bill,
    )
    assert resultat.exit_code == 0
    session.refresh(equipe.kevin)
    assert equipe.kevin.entreprise == "Cool Startup"


# Contrats


def test_la_gestion_cree_un_contrat(equipe):
    resultat = lancer(
        "contrats",
        "create",
        connecte=equipe.gestion,
        saisie=f"{equipe.kevin.id}\n500\n\n",
    )
    assert resultat.exit_code == 0
    assert "créé pour Kevin Casey" in resultat.output


def test_la_gestion_signe_un_contrat(equipe, session):
    resultat = lancer(
        "contrats",
        "update",
        str(equipe.en_attente.id),
        "--signe",
        connecte=equipe.gestion,
    )
    assert resultat.exit_code == 0
    session.refresh(equipe.en_attente)
    assert equipe.en_attente.signe


def test_le_filtre_des_contrats_non_signes(equipe):
    resultat = lancer("contrats", "list", "--non-signes", connecte=equipe.kate)
    assert "2000.00 €" in resultat.output
    assert "1000.00 €" not in resultat.output


# Événements


def test_un_commercial_cree_un_evenement(equipe):
    resultat = lancer(
        "evenements",
        "create",
        "--contrat",
        str(equipe.contrat.id),
        connecte=equipe.bill,
        saisie="Mariage\n04/06/2027 13:00\n05/06/2027 02:00\nCandé\n75\n\n",
    )
    assert resultat.exit_code == 0
    assert "Événement n°" in resultat.output


def test_le_filtre_des_evenements_sans_support(equipe):
    resultat = lancer("evenements", "list", "--sans-support", connecte=equipe.gestion)
    assert "Fête" in resultat.output


def test_evenements_show_affiche_la_fiche(equipe):
    resultat = lancer("evenements", "show", str(equipe.fete.id), connecte=equipe.kate)
    assert resultat.exit_code == 0
    assert "kevin@test.fr" in resultat.output


def test_la_gestion_attribue_un_support(equipe, session):
    resultat = lancer(
        "evenements",
        "update",
        str(equipe.fete.id),
        "--support",
        str(equipe.kate.id),
        connecte=equipe.gestion,
    )
    assert resultat.exit_code == 0
    session.refresh(equipe.fete)
    assert equipe.fete.support_id == equipe.kate.id


# Collaborateurs


def test_la_gestion_liste_les_collaborateurs(equipe):
    resultat = lancer("collaborateurs", "list", connecte=equipe.gestion)
    assert "kate" in resultat.output


def test_un_commercial_ne_liste_pas_les_collaborateurs(equipe):
    resultat = lancer("collaborateurs", "list", connecte=equipe.bill)
    assert resultat.exit_code == 1


def test_la_gestion_cree_un_collaborateur(equipe, session):
    resultat = lancer(
        "collaborateurs",
        "create",
        connecte=equipe.gestion,
        saisie=(
            "EE300\nPaul Durand\npaul@test.fr\n"
            f"{MOT_DE_PASSE}\n{MOT_DE_PASSE}\ncommercial\n"
        ),
    )
    assert resultat.exit_code == 0
    assert session.scalars(
        select(Collaborateur).where(Collaborateur.email == "paul@test.fr")
    ).one()


def test_la_gestion_change_le_departement(equipe, session):
    resultat = lancer(
        "collaborateurs",
        "update",
        str(equipe.kate.id),
        "--departement",
        "Commercial",
        connecte=equipe.gestion,
    )
    assert resultat.exit_code == 0
    session.refresh(equipe.kate)
    assert equipe.kate.role.nom == "commercial"


def test_la_suppression_demande_confirmation(equipe, session):
    kate_id = equipe.kate.id
    resultat = lancer(
        "collaborateurs", "delete", str(kate_id), connecte=equipe.gestion, saisie="y\n"
    )
    assert resultat.exit_code == 0
    assert (
        session.scalars(
            select(Collaborateur).where(Collaborateur.id == kate_id)
        ).first()
        is None
    )


def test_repondre_non_annule_la_suppression(equipe, session):
    kate_id = equipe.kate.id
    resultat = lancer(
        "collaborateurs", "delete", str(kate_id), connecte=equipe.gestion, saisie="n\n"
    )
    assert resultat.exit_code == 1
    assert (
        session.scalars(
            select(Collaborateur).where(Collaborateur.id == kate_id)
        ).first()
        is not None
    )
