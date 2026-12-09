"""Tests de la journalisation Sentry"""

import pytest
from click.testing import CliRunner

import epicevents
from crm import services
from lib import journal
from tests.donnees import MOT_DE_PASSE


def test_sans_dsn_sentry_reste_inactif(monkeypatch):
    appels = []
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    monkeypatch.setattr(
        journal.sentry_sdk, "init", lambda **options: appels.append(options)
    )
    journal.initialiser()
    assert appels == []


def test_avec_un_dsn_sentry_est_initialise(monkeypatch):
    appels = []
    monkeypatch.setenv("SENTRY_DSN", "https://cle@exemple.ingest.sentry.io/1")
    monkeypatch.setattr(
        journal.sentry_sdk, "init", lambda **options: appels.append(options)
    )
    journal.initialiser()
    assert appels[0]["dsn"] == "https://cle@exemple.ingest.sentry.io/1"
    assert appels[0]["data_collection"] == {
        "user_info": False,
        "stack_frame_variables": False,
    }


def test_la_commande_de_test_leve_une_erreur_inattendue():
    resultat = CliRunner().invoke(epicevents.cli, ["test-sentry"])
    assert isinstance(resultat.exception, RuntimeError)


@pytest.fixture
def evenements(monkeypatch):
    """Remplace l'envoi à Sentry (note les événements métier au lieu de les envoyer)"""
    notes = []
    monkeypatch.setattr(
        journal,
        "evenement",
        lambda message, **details: notes.append((message, details)),
    )
    return notes


def test_evenement_envoie_un_message_de_niveau_info(monkeypatch):
    messages = []
    monkeypatch.setattr(
        journal.sentry_sdk,
        "capture_message",
        lambda message, level: messages.append((message, level)),
    )
    journal.evenement("Contrat signé", contrat=3)
    assert messages == [("Contrat signé", "info")]


def test_la_creation_d_un_collaborateur_est_journalisee(session, equipe, evenements):
    services.creer_collaborateur(
        session,
        equipe.gestion,
        numero_employe="EE300",
        nom="Paul Durand",
        email="paul@test.fr",
        mot_de_passe=MOT_DE_PASSE,
        departement="commercial",
    )
    message, details = evenements[0]
    assert message == "Collaborateur crée"
    assert details["departement"] == "commercial"


def test_la_modification_d_un_collaborateur_est_journalisee(
    session, equipe, evenements
):
    services.modifier_collaborateur(
        session, equipe.gestion, equipe.kate.id, nom="Kate H."
    )
    message, details = evenements[0]
    assert message == "Collaborateur modifié"
    assert details["champs"] == "nom"


def test_la_signature_d_un_contrat_est_journalisee(session, equipe, evenements):
    services.modifier_contrat(session, equipe.gestion, equipe.en_attente.id, signe=True)
    assert evenements[0][0] == "Contrat signé"


def test_modifier_un_montant_n_est_pas_une_signature(session, equipe, evenements):
    services.modifier_contrat(
        session, equipe.gestion, equipe.en_attente.id, montant_restant="1500"
    )
    assert evenements == []
