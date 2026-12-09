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
    DEPARTEMENTS,
    clients_create,
    clients_list,
    clients_update,
    collaborateurs_create,
    collaborateurs_delete,
    collaborateurs_list,
    collaborateurs_update,
    contrats_create,
    contrats_list,
    contrats_update,
    evenements_create,
    evenements_list,
    evenements_show,
    evenements_update,
    login,
    logout,
    session_authentifiee,
)
from lib import journal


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
        choix_possibles = [
            Choice("clients", "Clients"),
            Choice("contrats", "Contrats"),
            Choice("evenements", "Événements"),
        ]
        if Action.LISTER_COLLABORATEURS in droits:
            choix_possibles.append(Choice("collaborateurs", "Collaborateurs"))
        choix_possibles += [
            Separator(),
            Choice("logout", "Se déconnecter"),
            Choice("quitter", "Quitter"),
        ]
        choix = inquirer.select(
            message=f"Epic Events — {nom} ({role})",
            choices=choix_possibles,
        ).execute()
        if choix == "clients":
            menu_clients(droits)
        elif choix == "contrats":
            menu_contrats(droits)
        elif choix == "evenements":
            menu_evenements(droits, role)
        elif choix == "collaborateurs":
            menu_collaborateurs(droits)
        elif choix == "logout":
            logout.callback()
        elif choix == "quitter":
            click.echo("Au revoir !")
            break


def _choisir(question: str, choix: list, si_vide: str) -> int | None:
    """Sélection aux flèches"""
    if not choix:
        click.echo(si_vide)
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
    return _choisir("Quel client ?", choix, "Aucun client disponible pour cette action")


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


def _libelle_contrat(contrat) -> str:
    """contrat dans la liste choix"""
    etat = "signé" if contrat.signe else "non signé"
    return (
        f"n{contrat.id} - {contrat.client.nom_complet} - "
        f"{contrat.montant_total:.2f} € ({etat})"
    )


def _choisir_contrat(action: Action) -> int | None:
    """Liste les contrats sur lesquels l'action est permise."""
    with session_authentifiee() as (session, collaborateur):
        choix = [
            Choice(contrat.id, _libelle_contrat(contrat))
            for contrat in services.lister_contrats(
                session, collaborateur, False, False
            )
            if a_le_droit(collaborateur, action, contrat)
        ]
    return _choisir(
        "Quel contrat ?", choix, "Aucun contart disponible pour cette action"
    )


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


# Événements


def _choisir_evenement(action: Action) -> int | None:
    """Liste les événements"""
    with session_authentifiee() as (session, collaborateur):
        choix = []
        for evenement in services.lister_evenements(session, collaborateur):
            if not a_le_droit(collaborateur, action, evenement):
                continue
            support = evenement.support.nom if evenement.support else "à attribuer"
            choix.append(
                Choice(
                    evenement.id,
                    f"n° {evenement.id} - {evenement.nom} "
                    f"({evenement.contrat.client.nom_complet}) - support : {support}",
                )
            )
    return _choisir(
        "Quel événement ?", choix, "Aucun événement disponible pour cette action"
    )


def _choisir_contrat_pour_evenement() -> int | None:
    """Contrats sur lesquels un nouvel événement est possible"""
    with session_authentifiee() as (session, collaborateur):
        choix = []
        for contrat in services.lister_contrats(session, collaborateur, False, False):
            try:
                services.contrat_pour_nouvel_evenement(
                    session, collaborateur, contrat.id
                )
            except ErreurMetier:
                continue
            choix.append(Choice(contrat.id, _libelle_contrat(contrat)))
    return _choisir(
        "Pour quel contrat ?",
        choix,
        "Aucun contrat signé et sans événement parmi vos clients",
    )


def _choisir_support() -> int | None:
    """Liste des collaborateurs de l'équipe support"""
    with session_authentifiee() as (session, collaborateur):
        choix = [
            Choice(employe.id, f"n° {employe.id} - {employe.nom}")
            for employe in services.lister_collaborateurs(session, collaborateur)
            if employe.role.nom == "support"
        ]
    return _choisir("Quel support ?", choix, "Aucun collaborateur")


def _creer_evenement() -> None:
    """Choisir le contrat"""
    contrat_id = _choisir_contrat_pour_evenement()
    if contrat_id is not None:
        evenements_create.callback(contrat_id=contrat_id)


def _modifier_evenement(droits: set) -> None:
    """Choisir l'événement"""
    evenement_id = _choisir_evenement(Action.MODIFIER_EVENEMENT)
    if evenement_id is None:
        return
    contrat_id = None
    if (
        Action.CREER_CONTRAT in droits
        and inquirer.confirm(
            message="Rattacher l'événement à un autre contrat ?", default=False
        ).execute()
    ):
        contrat_id = _choisir_contrat(Action.LIRE)
    evenements_update.callback(
        evenement_id=evenement_id,
        nom=_facultatif("Nouveau nom"),
        debut=_facultatif("Nouveau début (JJ/MM/AAAA HH:MM)"),
        fin=_facultatif("Nouvelle fin (JJ/MM/AAAA HH:MM)"),
        lieu=_facultatif("Nouveau lieu"),
        participants=_facultatif("Nouveau nombre de participants"),
        notes=_facultatif("Nouvelles notes"),
        support_id=None,
        contrat_id=contrat_id,
    )


def _attribuer_support() -> None:
    """Choisir l'événement, puis le support"""
    evenement_id = _choisir_evenement(Action.ATTRIBUER_SUPPORT)
    if evenement_id is None:
        return
    support_id = _choisir_support()
    if support_id is None:
        return
    evenements_update.callback(
        evenement_id=evenement_id,
        nom=None,
        debut=None,
        fin=None,
        lieu=None,
        participants=None,
        notes=None,
        support_id=support_id,
        contrat_id=None,
    )


def _voir_evenement() -> None:
    """Choisir un événement aux flèches et afficher sa fiche."""
    evenement_id = _choisir_evenement(Action.LIRE)
    if evenement_id is not None:
        evenements_show.callback(evenement_id=evenement_id)


def menu_evenements(droits: set, role: str) -> None:
    """Sous-menu Événements, filtres et actions selon le rôle"""
    while True:
        choix_possibles = [Choice("tous", "Afficher tous les événements")]
        if Action.ATTRIBUER_SUPPORT in droits:
            choix_possibles.append(Choice("sans_support", "Événements sans support"))
        if role == "support":
            choix_possibles.append(Choice("mes_evenements", "Mes événements"))
        choix_possibles.append(Choice("show", "Voir le détail d'un événement"))
        if Action.CREER_EVENEMENT in droits:
            choix_possibles.append(Choice("create", "Créer un événement"))
        if Action.MODIFIER_EVENEMENT in droits:
            choix_possibles.append(Choice("update", "Modifier un événement"))
        if Action.ATTRIBUER_SUPPORT in droits:
            choix_possibles.append(Choice("support", "Attribuer un support"))
        choix_possibles += [Separator(), Choice("retour", "Retour")]

        choix = inquirer.select(message="Événements", choices=choix_possibles).execute()
        if choix == "tous":
            _executer(
                evenements_list.callback, sans_support=False, mes_evenements=False
            )
        elif choix == "sans_support":
            _executer(evenements_list.callback, sans_support=True, mes_evenements=False)
        elif choix == "mes_evenements":
            _executer(evenements_list.callback, sans_support=False, mes_evenements=True)
        elif choix == "show":
            _executer(_voir_evenement)
        elif choix == "create":
            _executer(_creer_evenement)
        elif choix == "update":
            _executer(_modifier_evenement, droits)
        elif choix == "support":
            _executer(_attribuer_support)
        elif choix == "retour":
            break


# Collaborateurs


def _choisir_collaborateur() -> int | None:
    """Liste de tous les collaborateurs"""
    with session_authentifiee() as (session, collaborateur):
        choix = [
            Choice(employe.id, f"n° {employe.id} - {employe.nom} ({employe.role.nom})")
            for employe in services.lister_collaborateurs(session, collaborateur)
        ]
    return _choisir("Quel collaborateur ?", choix, "Aucun collaborateur.")


def _modifier_collaborateur() -> None:
    """Choisir le collaborateur"""
    collaborateur_id = _choisir_collaborateur()
    if collaborateur_id is None:
        return
    numero = _facultatif("Nouveau numéro d'employé")
    nom = _facultatif("Nouveau nom")
    email = _facultatif("Nouvel email")
    departement = inquirer.select(
        message="Département :",
        choices=[Choice(None, "Inchangé")]
        + [Choice(nom_role, nom_role) for nom_role in DEPARTEMENTS.choices],
    ).execute()
    nouveau_mot_de_passe = inquirer.confirm(
        message="Attribuer un nouveau mot de passe ?", default=False
    ).execute()
    collaborateurs_update.callback(
        collaborateur_id=collaborateur_id,
        numero=numero,
        nom=nom,
        email=email,
        departement=departement,
        nouveau_mot_de_passe=nouveau_mot_de_passe,
    )


def _supprimer_collaborateur() -> None:
    """Choisir le collaborateur"""
    collaborateur_id = _choisir_collaborateur()
    if collaborateur_id is not None:
        collaborateurs_delete.callback(collaborateur_id=collaborateur_id)


def menu_collaborateurs(droits: set) -> None:
    """Sous-menu Collaborateurs"""
    while True:
        choix_possibles = [Choice("list", "Afficher les collaborateurs")]
        if Action.CREER_COLLABORATEUR in droits:
            choix_possibles.append(Choice("create", "Créer un collaborateur"))
        if Action.MODIFIER_COLLABORATEUR in droits:
            choix_possibles.append(Choice("update", "Modifier un collaborateur"))
        if Action.SUPPRIMER_COLLABORATEUR in droits:
            choix_possibles.append(Choice("delete", "Supprimer un collaborateur"))
        choix_possibles += [Separator(), Choice("retour", "Retour")]

        choix = inquirer.select(
            message="Collaborateurs", choices=choix_possibles
        ).execute()
        if choix == "list":
            _executer(collaborateurs_list.callback)
        elif choix == "create":
            _executer(collaborateurs_create.callback)
        elif choix == "update":
            _executer(_modifier_collaborateur)
        elif choix == "delete":
            _executer(_supprimer_collaborateur)
        elif choix == "retour":
            break


if __name__ == "__main__":
    journal.initialiser()
    menu_principal()
