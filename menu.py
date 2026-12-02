"""Menu interactif avec navigation avec les flèches
le menu ne contient aucune regle metier. il appelle les commande
"""

import click
from InquirerPy import inquirer
from InquirerPy.base.control import Choice
from InquirerPy.separator import Separator

from crm import services
from crm.auth import collaborateur_connecte
from crm.database import SessionLocal
from crm.exceptions import ErreurMetier
from crm.permissions import Action, a_le_droit, role_autorise
from epicevents import (
    clients_create,
    clients_list,
    clients_update,
    login,
    logout,
    session_authentifiee,
    contrats_create,
    contrats_list,
    contrats_update,
)


def _executer(fonction, *args, **kwargs) -> None:
    """Lance une action (une erreur prévue s'affiche sans quitter le menu)"""
    try:
        fonction(*args, **kwargs)
    except click.ClickException as erreur:
        click.secho(f"Erreur : {erreur.message}", fg="red")
    except click.Abort:
        click.echo("Annulé")
    click.pause("\nAppuyez sur une touche pour revenir au menu")


def _facultatif(message: str) -> str | None:
    """Saisie libre (vide = inchangé (None))"""
    valeur = inquirer.text(message=f"{message} (vide = inchangé) :").execute()
    return valeur or None


def _utilisateur():
    """Renvoie (nom, rôle, droits) de la personne connectée, ou None"""
    with SessionLocal() as session:
        try:
            collaborateur = collaborateur_connecte(session)
        except ErreurMetier:
            return None
        droits = {action for action in Action if role_autorise(collaborateur, action)}
        return collaborateur.nom, collaborateur.role.nom, droits


# Connexion et menu principal


def _menu_connexion() -> bool:
    """Propose de se connecter ; renvoie False si l'utilisateur quitte"""
    choix = inquirer.select(
        message="Epic Events — vous n'êtes pas connecté",
        choices=[
            Choice("login", "Se connecter"),
            Separator(),
            Choice("quitter", "Quitter"),
        ],
    ).execute()
    if choix == "quitter":
        return False
    _executer(login.callback, email=inquirer.text(message="Email :").execute())
    return True


def menu_principal() -> None:
    """Boucle principale : connexion, puis navigation selon le rôle"""
    while True:
        utilisateur = _utilisateur()
        if utilisateur is None:
            if not _menu_connexion():
                break
            continue
        nom, role, droits = utilisateur
        choix = inquirer.select(
            message=f"Epic Events — {nom} ({role})",
            choices=[
                Choice("clients", "Clients"),
                Choice("contrats", "Contrats"),
                Separator(),
                Choice("logout", "Se déconnecter"),
                Choice("quitter", "Quitter"),
            ],
        ).execute()
        if choix == "clients":
            menu_clients(droits)
        elif choix == "contrats":
            menu_contrats(droits)
        elif choix == "logout":
            logout.callback()
        elif choix == "quitter":
            click.echo("Au revoir !")
            break


def _choisir(question: str, choix: list) -> int | None:
    """Sélection aux flèches"""
    if not choix:
        click.echo("Aucun élément disponible pour cette action")
        return None
    choix += [Separator(), Choice(None, "Retour")]
    return inquirer.select(message=question, choices=choix).execute()


# Clients


def _choisir_client(action: Action) -> int | None:
    """Liste les clients sur lesquels l'action est permise"""
    with session_authentifiee() as (session, collaborateur):
        choix = [
            Choice(client.id, f"n° {client.id} - {client.nom_complet}")
            for client in services.lister_clients(session, collaborateur)
            if a_le_droit(collaborateur, action, client)
        ]
    return _choisir("Quel client ?", choix)


def _modifier_client() -> None:
    """Choisir le client, puis les champs à changer"""
    client_id = _choisir_client(Action.MODIFIER_CLIENT)
    if client_id is None:
        return
    clients_update.callback(
        client_id=client_id,
        nom=_facultatif("Nouveau nom complet"),
        email=_facultatif("Nouvel email"),
        telephone=_facultatif("Nouveau téléphone"),
        entreprise=_facultatif("Nouvelle entreprise"),
    )


def menu_clients(droits: set) -> None:
    """Sous-menu Clients (seules les actions permises sont proposées)"""
    while True:
        choix_possibles = [Choice("list", "Afficher les clients")]
        if Action.CREER_CLIENT in droits:
            choix_possibles.append(Choice("create", "Créer un client"))
        if Action.MODIFIER_CLIENT in droits:
            choix_possibles.append(Choice("update", "Modifier un client"))
        choix_possibles += [Separator(), Choice("retour", "Retour")]

        choix = inquirer.select(message="Clients", choices=choix_possibles).execute()
        if choix == "list":
            _executer(clients_list.callback)
        elif choix == "create":
            _executer(clients_create.callback)
        elif choix == "update":
            _executer(_modifier_client)
        elif choix == "retour":
            break


# Contrats


def _choisir_contrat(action: Action) -> int | None:
    """Liste les contrats sur lesquels l'action est permise."""
    with session_authentifiee() as (session, collaborateur):
        choix = [
            Choice(
                contrat.id,
                f"n° {contrat.id} - {contrat.client.nom_complet} - "
                f"{contrat.montant_total:.2f} € "
                f"({'signé' if contrat.signe else 'non signé'})",
            )
            for contrat in services.lister_contrats(
                session, collaborateur, False, False
            )
            if a_le_droit(collaborateur, action, contrat)
        ]
    return _choisir("Quel contrat ?", choix)


def _modifier_contrat(droits: set) -> None:
    """Choisir le contrat, puis les champs à changer selon le rôle."""
    contrat_id = _choisir_contrat(Action.MODIFIER_CONTRAT)
    if contrat_id is None:
        return
    montant_total = _facultatif("Nouveau montant total")
    montant_restant = _facultatif("Nouveau reste à payer")
    client_id = None
    if (
        Action.CREER_CONTRAT in droits
        and inquirer.confirm(
            message="Rattacher le contrat à un autre client ?", default=False
        ).execute()
    ):
        client_id = _choisir_client(Action.LIRE)
    signe = None
    if Action.SIGNER_CONTRAT in droits:
        signe = inquirer.select(
            message="Signature :",
            choices=[
                Choice(None, "Inchangée"),
                Choice(True, "Signer le contrat"),
                Choice(False, "Annuler la signature"),
            ],
        ).execute()
    contrats_update.callback(
        contrat_id=contrat_id,
        montant_total=montant_total,
        montant_restant=montant_restant,
        client_id=client_id,
        signe=signe,
    )


def menu_contrats(droits: set) -> None:
    """Sous-menu Contrats : listes filtrées et actions permises."""
    while True:
        choix_possibles = [
            Choice("tous", "Afficher tous les contrats"),
            Choice("non_signes", "Contrats non signés"),
            Choice("non_payes", "Contrats pas encore payés"),
        ]
        if Action.CREER_CONTRAT in droits:
            choix_possibles.append(Choice("create", "Créer un contrat"))
        if Action.MODIFIER_CONTRAT in droits:
            choix_possibles.append(Choice("update", "Modifier un contrat"))
        choix_possibles += [Separator(), Choice("retour", "Retour")]

        choix = inquirer.select(message="Contrats", choices=choix_possibles).execute()
        if choix == "tous":
            _executer(contrats_list.callback, non_signes=False, non_payes=False)
        elif choix == "non_signes":
            _executer(contrats_list.callback, non_signes=True, non_payes=False)
        elif choix == "non_payes":
            _executer(contrats_list.callback, non_signes=False, non_payes=True)
        elif choix == "create":
            _executer(contrats_create.callback)
        elif choix == "update":
            _executer(_modifier_contrat, droits)
        elif choix == "retour":
            break


if __name__ == "__main__":
    menu_principal()
