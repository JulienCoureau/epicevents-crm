"""Tests du script de création du premier compte gestion"""

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import create_manager
from crm.models import Collaborateur
from tests.donnees import MOT_DE_PASSE


def brancher(monkeypatch, session, reponses, mots_de_passe):
    """Base de test (réponses prévues pour input et getpass)"""
    monkeypatch.setattr(
        create_manager, "SessionLocal", sessionmaker(bind=session.get_bind())
    )
    reponses = iter(reponses)
    mots_de_passe = iter(mots_de_passe)
    monkeypatch.setattr("builtins.input", lambda question: next(reponses))
    monkeypatch.setattr(create_manager, "getpass", lambda question: next(mots_de_passe))


def compte(session, email):
    """Le collaborateur qui a cet email, ou None"""
    return session.scalars(
        select(Collaborateur).where(Collaborateur.email == email)
    ).first()


def test_cree_un_compte_gestion(session, monkeypatch, capsys):
    brancher(
        monkeypatch,
        session,
        ["EE001", "Alice", " Alice@Epic.fr "],
        [MOT_DE_PASSE, MOT_DE_PASSE],
    )
    create_manager.main()
    assert compte(session, "alice@epic.fr").role.nom == "gestion"
    assert "Employé Alice créé" in capsys.readouterr().out


def test_un_email_invalide_est_redemande(session, monkeypatch, capsys):
    brancher(
        monkeypatch,
        session,
        ["EE001", "Alice", "pas-un-email", "alice@epic.fr"],
        [MOT_DE_PASSE, MOT_DE_PASSE],
    )
    create_manager.main()
    assert "Adresse email invalide" in capsys.readouterr().out
    assert compte(session, "alice@epic.fr") is not None


def test_un_numero_trop_long_est_redemande(session, monkeypatch, capsys):
    brancher(
        monkeypatch,
        session,
        ["E" * 21, "EE001", "Alice", "alice@epic.fr"],
        [MOT_DE_PASSE, MOT_DE_PASSE],
    )
    create_manager.main()
    assert "dépasse 20 caractères" in capsys.readouterr().out


def test_un_mot_de_passe_trop_court_est_redemande(session, monkeypatch, capsys):
    brancher(
        monkeypatch,
        session,
        ["EE001", "Alice", "alice@epic.fr"],
        ["court", MOT_DE_PASSE, MOT_DE_PASSE],
    )
    create_manager.main()
    assert "12 caractères" in capsys.readouterr().out


def test_un_doublon_est_signale(session, monkeypatch, capsys):
    brancher(
        monkeypatch,
        session,
        ["EE001", "Alice", "alice@epic.fr", "EE001", "Alice", "alice@epic.fr"],
        [MOT_DE_PASSE] * 4,
    )
    create_manager.main()
    create_manager.main()
    assert "existe déjà" in capsys.readouterr().out
