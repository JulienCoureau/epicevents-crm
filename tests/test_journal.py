"""Tests de la journalisation Sentry"""

from click.testing import CliRunner

import epicevents
from lib import journal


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
