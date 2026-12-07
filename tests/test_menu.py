"""Tests du menu interactif"""

from types import SimpleNamespace

import pytest
from click.testing import CliRunner
from InquirerPy.base.control import Choice
from sqlalchemy.orm import sessionmaker

import menu
from crm import auth
from tests.donnees import MOT_DE_PASSE


class FauxInquirer:
    """Donne les réponses prévues"""

    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.questions = []

    def _repondre(self, message, **options):
        self.questions.append((message, options.get("choices", [])))
        reponse = self.reponses.pop(0)
        return SimpleNamespace(execute=lambda: reponse)

    select = _repondre
    text = _repondre
    confirm = _repondre


def valeurs(choix):
    """Valeurs des entrées d'un menu"""
    return [entree.value for entree in choix if isinstance(entree, Choice)]


@pytest.fixture
def jouer(equipe, session, monkeypatch):
    """Lance le menu avec des réponses prévues"""
    monkeypatch.setattr(menu, "SessionLocal", sessionmaker(bind=session.get_bind()))

    def lancer_menu(reponses, connecte=None, saisie=None):
        if connecte is not None:
            auth.enregistrer_jeton(auth.creer_jeton(connecte))
        faux = FauxInquirer(reponses)
        monkeypatch.setattr(menu, "inquirer", faux)
        with CliRunner().isolation(input=saisie) as (sortie, _, _):
            menu.menu_principal()
            texte = sortie.getvalue().decode()
        return texte, faux.questions

    return lancer_menu


# Connexion et menu principal


def test_sans_connexion_le_menu_propose_de_se_connecter(jouer):
    _, questions = jouer(["quitter"])
    message, choix = questions[0]
    assert "pas connecté" in message
    assert valeurs(choix) == ["login", "quitter"]


def test_connexion_depuis_le_menu(jouer):
    texte, _ = jouer(["login", "bill@test.fr", "quitter"], saisie=f"{MOT_DE_PASSE}\n")
    assert "Connecté : bill (commercial)" in texte
    assert "Au revoir" in texte


def test_la_gestion_voit_le_menu_collaborateurs(jouer, equipe):
    _, questions = jouer(["quitter"], connecte=equipe.gestion)
    assert "collaborateurs" in valeurs(questions[0][1])


def test_un_commercial_ne_voit_pas_le_menu_collaborateurs(jouer, equipe):
    _, questions = jouer(["quitter"], connecte=equipe.bill)
    assert "collaborateurs" not in valeurs(questions[0][1])


def test_se_deconnecter_depuis_le_menu(jouer, equipe):
    jouer(["logout", "quitter"], connecte=equipe.bill)
    assert not auth.FICHIER_JETON.exists()


# Clients


def test_le_support_ne_peut_que_lire_les_clients(jouer, equipe):
    _, questions = jouer(["clients", "retour", "quitter"], connecte=equipe.kate)
    assert valeurs(questions[1][1]) == ["list", "retour"]


def test_afficher_les_clients(jouer, equipe):
    texte, _ = jouer(["clients", "list", "retour", "quitter"], connecte=equipe.bill)
    assert "Kevin Casey" in texte


def test_modifier_un_client_choisi_aux_fleches(jouer, equipe, session):
    jouer(
        ["clients", "update", equipe.kevin.id, "", "", "", "Cool Startup"]
        + ["retour", "quitter"],
        connecte=equipe.bill,
    )
    session.refresh(equipe.kevin)
    assert equipe.kevin.entreprise == "Cool Startup"


# Contrats


def test_le_filtre_des_contrats_non_signes(jouer, equipe):
    texte, _ = jouer(
        ["contrats", "non_signes", "retour", "quitter"], connecte=equipe.kate
    )
    assert "2000.00 €" in texte
    assert "1000.00 €" not in texte


def test_la_gestion_signe_un_contrat_depuis_le_menu(jouer, equipe, session):
    jouer(
        ["contrats", "update", equipe.en_attente.id, "", "", False, True]
        + ["retour", "quitter"],
        connecte=equipe.gestion,
    )
    session.refresh(equipe.en_attente)
    assert equipe.en_attente.signe


# Événements


def test_un_commercial_cree_un_evenement_depuis_le_menu(jouer, equipe):
    texte, _ = jouer(
        ["evenements", "create", equipe.contrat.id, "retour", "quitter"],
        connecte=equipe.bill,
        saisie="Mariage\n04/06/2027 13:00\n05/06/2027 02:00\nCandé\n75\n\n",
    )
    assert "Événement n°" in texte


def test_la_gestion_attribue_un_support_depuis_le_menu(jouer, equipe, session):
    jouer(
        ["evenements", "support", equipe.fete.id, equipe.kate.id]
        + ["retour", "quitter"],
        connecte=equipe.gestion,
    )
    session.refresh(equipe.fete)
    assert equipe.fete.support_id == equipe.kate.id


def test_voir_la_fiche_d_un_evenement(jouer, equipe):
    texte, _ = jouer(
        ["evenements", "show", equipe.fete.id, "retour", "quitter"],
        connecte=equipe.kate,
    )
    assert "kevin@test.fr" in texte


def test_mes_evenements_n_est_propose_qu_au_support(jouer, equipe):
    _, questions = jouer(["evenements", "retour", "quitter"], connecte=equipe.kate)
    assert "mes_evenements" in valeurs(questions[1][1])


def test_une_liste_vide_affiche_un_message(jouer, equipe):
    texte, _ = jouer(
        ["evenements", "update", "retour", "quitter"], connecte=equipe.kate
    )
    assert "Aucun événement disponible" in texte


# Collaborateurs


def test_la_gestion_change_un_departement_depuis_le_menu(jouer, equipe, session):
    jouer(
        ["collaborateurs", "update", equipe.kate.id, "", "", "", "commercial", False]
        + ["retour", "quitter"],
        connecte=equipe.gestion,
    )
    session.refresh(equipe.kate)
    assert equipe.kate.role.nom == "commercial"


def test_une_erreur_prevue_s_affiche_sans_quitter_le_menu(jouer, equipe):
    texte, _ = jouer(
        ["collaborateurs", "delete", equipe.bill.id, "retour", "quitter"],
        connecte=equipe.gestion,
    )
    assert "Réattribuez" in texte
    assert "Au revoir" in texte


def test_repondre_non_annule_la_suppression(jouer, equipe):
    texte, _ = jouer(
        ["collaborateurs", "delete", equipe.kate.id, "retour", "quitter"],
        connecte=equipe.gestion,
        saisie="n\n",
    )
    assert "Annulé" in texte
