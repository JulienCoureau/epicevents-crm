"""Tests de la gestion des collaborateurs (gestion)"""

import pytest
from sqlalchemy import select

from crm import services
from crm.exceptions import DonneesInvalides, ObjetIntrouvable
from crm.models import Client, Collaborateur, Role
from crm.passwords import verifier_mot_de_passe
from crm.permissions import PermissionRefusee
from tests.donnees import MOT_DE_PASSE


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


# Modification


def test_la_gestion_modifie_le_nom_et_l_email(session, equipe):
    bill = equipe["bill"]
    services.modifier_collaborateur(
        session, equipe["gestion"], bill.id, nom="Bill Boquet", email=" Bill@Epic.fr "
    )
    assert bill.nom == "Bill Boquet"
    assert bill.email == "bill@epic.fr"


def test_la_gestion_change_le_departement(session, equipe):
    bill = equipe["bill"]
    services.modifier_collaborateur(
        session, equipe["gestion"], bill.id, departement="support"
    )
    assert bill.role.nom == "support"


def test_la_gestion_attribue_un_nouveau_mot_de_passe(session, equipe):
    bill = equipe["bill"]
    services.modifier_collaborateur(
        session, equipe["gestion"], bill.id, mot_de_passe=MOT_DE_PASSE
    )
    assert verifier_mot_de_passe(bill.mot_de_passe_hache, MOT_DE_PASSE)


def test_un_commercial_ne_modifie_pas_de_collaborateur(session, equipe):
    with pytest.raises(PermissionRefusee):
        services.modifier_collaborateur(
            session, equipe["bill"], equipe["gestion"].id, nom="Pirate"
        )


def test_un_email_deja_pris_est_refuse_a_la_modification(session, equipe):
    with pytest.raises(DonneesInvalides, match="email"):
        services.modifier_collaborateur(
            session, equipe["gestion"], equipe["bill"].id, email="gestion@test.fr"
        )


def test_garder_son_propre_email_n_est_pas_un_doublon(session, equipe):
    bill = equipe["bill"]
    services.modifier_collaborateur(
        session, equipe["gestion"], bill.id, email="bill@test.fr"
    )
    assert bill.email == "bill@test.fr"


def test_un_commercial_qui_a_des_clients_ne_change_pas_de_departement(session, equipe):
    bill = equipe["bill"]
    session.add(Client(nom_complet="Kevin", email="kevin@test.fr", commercial=bill))
    session.commit()
    with pytest.raises(DonneesInvalides, match="Réattribuez"):
        services.modifier_collaborateur(
            session, equipe["gestion"], bill.id, departement="support"
        )
    assert bill.role.nom == "commercial"


def test_une_modification_invalide_ne_change_rien(session, equipe):
    bill = equipe["bill"]
    with pytest.raises(DonneesInvalides):
        services.modifier_collaborateur(
            session, equipe["gestion"], bill.id, nom="Nouveau", email="pas-un-email"
        )
    assert bill.nom == "bill"


def test_un_collaborateur_inexistant_est_signale(session, equipe):
    with pytest.raises(ObjetIntrouvable):
        services.modifier_collaborateur(session, equipe["gestion"], 999, nom="X")


# Suppression


def test_la_gestion_supprime_un_collaborateur(session, equipe):
    bill_id = equipe["bill"].id
    nom = services.supprimer_collaborateur(session, equipe["gestion"], bill_id)
    assert nom == "bill"
    assert session.get(Collaborateur, bill_id) is None


def test_un_commercial_ne_supprime_pas_de_collaborateur(session, equipe):
    gestion_id = equipe["gestion"].id
    with pytest.raises(PermissionRefusee):
        services.supprimer_collaborateur(session, equipe["bill"], gestion_id)
    assert session.get(Collaborateur, gestion_id) is not None


def test_un_commercial_qui_a_des_clients_n_est_pas_supprimer(session, equipe):
    bill = equipe["bill"]
    session.add(Client(nom_complet="Kevin", email="kevin@test.fr", commercial=bill))
    session.commit()
    with pytest.raises(DonneesInvalides, match="Réattribuez"):
        services.supprimer_collaborateur(session, equipe["gestion"], bill.id)
    assert session.get(Collaborateur, bill.id) is not None


def test_la_gestion_ne_supprime_pas_son_propre_compte(session, equipe):
    gestion = equipe["gestion"]
    with pytest.raises(DonneesInvalides, match="propre compte"):
        services.supprimer_collaborateur(session, gestion, gestion.id)


def test_supprimer_un_collaborateur_inexistant_est_signale(session, equipe):
    with pytest.raises(ObjetIntrouvable):
        services.supprimer_collaborateur(session, equipe["gestion"], 999)


# Verifications create compte


def test_un_numero_libre_est_accepte_et_nettoye(session, equipe):
    numero = services.numero_employe_disponible(session, equipe["gestion"], " EE300 ")
    assert numero == "EE300"


def test_un_numero_deja_pris_est_refuse_des_la_saisie(session, equipe):
    with pytest.raises(DonneesInvalides, match="déjà pris"):
        services.numero_employe_disponible(session, equipe["gestion"], "BILL")


def test_un_email_deja_pris_est_refuse_des_la_saisie(session, equipe):
    with pytest.raises(DonneesInvalides, match="déjà pris"):
        services.email_collaborateur_disponible(
            session, equipe["gestion"], " Bill@Test.fr "
        )


def test_un_commercial_ne_peut_pas_tester_les_identifiants(session, equipe):
    with pytest.raises(PermissionRefusee):
        services.numero_employe_disponible(session, equipe["bill"], "EE999")


def test_mot_de_passe_valide_refuse_un_mot_de_passe_trop_court():
    with pytest.raises(DonneesInvalides, match="12"):
        services.mot_de_passe_valide("court")


def test_collaborateur_supprimable_ne_supprime_rien(session, equipe):
    bill = equipe["bill"]
    assert (
        services.collaborateur_supprimable(session, equipe["gestion"], bill.id) is bill
    )
    assert session.get(Collaborateur, bill.id) is not None
