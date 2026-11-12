"""Tests de la gestion des collaborateurs (gestion)"""

import pytest
from sqlalchemy import select

from crm import services
from crm.exceptions import DonneesInvalides
from crm.models import Collaborateur, Role
from crm.passwords import verifier_mot_de_passe
from crm.permissions import PermissionRefusee

MOT_DE_PASSE = "codeSecret2026!"


@pytest.fixture
def equipe(session):
    """Une gestionnaire et un commercial"""
    roles = {role.nom: role for role in session.scalars(select(Role))}

    def employe(nom, role):
        return Collaborateur(
            numero_employe=nom.upper(),
            nom=nom,
            email=f"{nom}@test.fr",
            mot_de_passe_hache="empreinte-factice",
            role=roles[role],
        )

    gestion = employe("gestion", "gestion")
    bill = employe("bill", "commercial")
    session.add_all([gestion, bill])
    session.commit()
    return {"gestion": gestion, "bill": bill}


def creer(session, equipe, auteur="gestion", **valeurs):
    """Collaborateur avec des valeurs valides par défaut"""
    donnees = {
        "numero_employe": "EE300",
        "nom": "Kate Hastroff",
        "email": "kate@test.fr",
        "mot_de_passe": MOT_DE_PASSE,
        "departement": "support",
    }
    donnees.update(valeurs)
    return services.creer_collaborateur(session, equipe[auteur], **donnees)


# Liste


def test_la_gestion_liste_les_collaborateurs(session, equipe):
    noms = [c.nom for c in services.lister_collaborateurs(session, equipe["gestion"])]
    assert noms == ["gestion", "bill"]


def test_un_commercial_ne_liste_pas_les_collaborateurs(session, equipe):
    with pytest.raises(PermissionRefusee):
        services.lister_collaborateurs(session, equipe["bill"])


# Création


def test_la_gestion_cree_un_collaborateur(session, equipe):
    kate = creer(session, equipe)
    assert kate.role.nom == "support"
    assert kate.email == "kate@test.fr"


def test_le_mot_de_passe_est_stocke_hache(session, equipe):
    kate = creer(session, equipe)
    assert kate.mot_de_passe_hache != MOT_DE_PASSE
    assert verifier_mot_de_passe(kate.mot_de_passe_hache, MOT_DE_PASSE)


def test_le_departement_ne_tient_pas_compte_des_majuscules(session, equipe):
    assert creer(session, equipe, departement=" Support ").role.nom == "support"


def test_un_commercial_ne_cree_pas_de_collaborateur(session, equipe):
    with pytest.raises(PermissionRefusee):
        creer(session, equipe, auteur="bill")


def test_un_departement_inconnu_est_refuse(session, equipe):
    with pytest.raises(DonneesInvalides, match="Département inconnu"):
        creer(session, equipe, departement="stagiaire")


def test_un_mot_de_passe_trop_court_est_refuse(session, equipe):
    with pytest.raises(DonneesInvalides, match="12 caractères"):
        creer(session, equipe, mot_de_passe="court")


def test_un_email_deja_pris_est_refuse(session, equipe):
    with pytest.raises(DonneesInvalides, match="email"):
        creer(session, equipe, email="BILL@test.fr")


def test_un_numero_deja_pris_est_refuse(session, equipe):
    with pytest.raises(DonneesInvalides, match="numéro"):
        creer(session, equipe, numero_employe="BILL")


def test_un_numero_trop_long_est_refuse(session, equipe):
    with pytest.raises(DonneesInvalides, match="dépasse"):
        creer(session, equipe, numero_employe="X" * 21)
