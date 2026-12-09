"""Journalisation avec Sentry"""

import sentry_sdk

from crm.config import sentry_dsn


def initialiser() -> None:
    """Active Sentry"""
    dsn = sentry_dsn()
    if dsn:
        sentry_sdk.init(
            dsn=dsn,
            data_collection={"user_info": False, "stack_frame_variables": False},
        )


def evenement(message: str, **details) -> None:
    """Envoie un événement métier à Sentry"""
    with sentry_sdk.new_scope() as scope:
        for cle, valeur in details.items():
            scope.set_tag(cle, str(valeur))
        sentry_sdk.capture_message(message, level="info")
