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
