"""Affichage en tableaux
donnée saisies par les utilisateurs sont neutralisées avec escape
les crochets dans un nom ne doivent jamais etre interprétés par rich
"""

from rich.console import Console
from rich.table import Table
from rich.markup import escape


from crm.models import Client, Collaborateur, Contrat, Evenement
from crm.validators import FUSEAU

console = Console()

FORMAT_DATE = "%d/%m/%Y"
FORMAT_DATE_HEURE = "%d/%m/%Y %H:%M"


def _texte(valeur) -> str:
    """neutralise le formatage rich d'une donnée saisie par un utilisateur"""
    return escape(str(valeur or ""))


def _date(moment, format_date: str) -> str:
    """Ecrit une date à l'heure de paris"""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=FUSEAU)
    return moment.astimezone(FUSEAU).strftime(format_date)


def _afficher(table: Table, nb_lignes: int, message_si_vide: str) -> None:
    """Affiche le tableau, ou un message s'il n'y a rien à montrer."""
    if nb_lignes == 0:
        console.print(f"[italic]{message_si_vide}[/italic]")
    else:
        console.print(table)


def afficher_clients(clients: list[Client]) -> None:
    """Tableau des clients."""
    table = Table(title="Clients")
    for colonne in (
        "ID",
        "Nom",
        "Email",
        "Téléphone",
        "Entreprise",
        "Commercial",
        "Créé le",
        "Mis à jour le",
    ):
        table.add_column(colonne, overflow="fold")
    for client in clients:
        table.add_row(
            str(client.id),
            _texte(client.nom_complet),
            _texte(client.email),
            _texte(client.telephone),
            _texte(client.entreprise),
            _texte(client.commercial.nom),
            _date(client.date_creation, FORMAT_DATE),
            _date(client.derniere_mise_a_jour, FORMAT_DATE),
        )
    _afficher(table, len(clients), "Aucun client.")


def afficher_contrats(contrats: list[Contrat]) -> None:
    """Tableau des contrats."""
    table = Table(title="Contrats")
    for colonne in (
        "ID",
        "Client",
        "Commercial",
        "Montant total",
        "Reste à payer",
        "Créé le",
        "Signé",
    ):
        table.add_column(colonne, overflow="fold")
    for contrat in contrats:
        table.add_row(
            str(contrat.id),
            _texte(contrat.client.nom_complet),
            _texte(contrat.client.commercial.nom),
            f"{contrat.montant_total:.2f} €",
            f"{contrat.montant_restant:.2f} €",
            _date(contrat.date_creation, FORMAT_DATE),
            "Oui" if contrat.signe else "Non",
        )
    _afficher(table, len(contrats), "Aucun contrat.")


def _support(evenement: Evenement) -> str:
    """Nom du support"""
    if evenement.support is None:
        return "[red]À attribuer[/red]"
    return _texte(evenement.support.nom)


def afficher_evenements(evenements: list[Evenement]) -> None:
    """Liste compacte des événements"""
    table = Table(title="Événements")
    for colonne in ("ID", "Nom", "Client", "Début", "Support", "Participants"):
        table.add_column(colonne, overflow="fold")
    for evenement in evenements:
        table.add_row(
            str(evenement.id),
            _texte(evenement.nom),
            _texte(evenement.contrat.client.nom_complet),
            _date(evenement.date_debut, FORMAT_DATE_HEURE),
            _support(evenement),
            str(evenement.participants),
        )
    _afficher(table, len(evenements), "Aucun événement.")


def afficher_evenement(evenement: Evenement) -> None:
    """Fiche complète d'un événement (une information par ligne)"""
    client = evenement.contrat.client
    table = Table(title=f"Événement n° {evenement.id}", show_header=False)
    table.add_column("Champ", style="bold")
    table.add_column("Valeur", overflow="fold")
    for champ, valeur in (
        ("Nom", _texte(evenement.nom)),
        ("Contrat", f"n° {evenement.contrat_id}"),
        ("Client", _texte(client.nom_complet)),
        ("Email du client", _texte(client.email)),
        ("Téléphone du client", _texte(client.telephone)),
        ("Commercial", _texte(client.commercial.nom)),
        ("Début", _date(evenement.date_debut, FORMAT_DATE_HEURE)),
        ("Fin", _date(evenement.date_fin, FORMAT_DATE_HEURE)),
        ("Support", _support(evenement)),
        ("Lieu", _texte(evenement.lieu)),
        ("Participants", str(evenement.participants)),
        ("Notes", _texte(evenement.notes)),
    ):
        table.add_row(champ, valeur)
    console.print(table)


def afficher_collaborateurs(collaborateurs: list[Collaborateur]) -> None:
    """Tableau collaborateurs"""
    table = Table(title="Collaborateurs")
    for colonne in ("ID", "N° employé", "Nom", "Email", "Département"):
        table.add_column(colonne, overflow="fold")
    for employe in collaborateurs:
        table.add_row(
            str(employe.id),
            _texte(employe.numero_employe),
            _texte(employe.nom),
            _texte(employe.email),
            employe.role.nom,
        )
    _afficher(table, len(collaborateurs), "Aucun collaborateur")
