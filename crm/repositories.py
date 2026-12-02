"""Accès aux données"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from crm.models import Client, Contrat, Evenement, Collaborateur, Role


class Repository:
    """Base commune : garde la session et retrouve un objet par son id."""

    modele = None

    def __init__(self, session: Session) -> None:
        self.session = session

    def obtenir(self, identifiant: int):
        """Retourne l'objet d'id donné, ou None s'il n'existe pas."""
        return self.session.get(self.modele, identifiant)

    def ajouter(self, objet) -> None:
        """Ajoute un nouvel objet à la session."""
        self.session.add(objet)

    def supprimer(self, objet) -> None:
        """Retire un objet"""
        self.session.delete(objet)


class ClientRepository(Repository):
    """Requêtes sur les clients."""

    modele = Client

    def lister(self) -> list[Client]:
        """Tous les clients, par ordre d'id."""
        return list(self.session.scalars(select(Client).order_by(Client.id)))

    def trouver_par_email(self, email: str) -> Client | None:
        """Le client qui a cet email, ou None."""
        return self.session.scalars(
            select(Client).where(Client.email == email)
        ).one_or_none()


class ContratRepository(Repository):
    """Requêtes sur les contrats."""

    modele = Contrat

    def lister(
        self, non_signes: bool = False, non_payes: bool = False
    ) -> list[Contrat]:
        """Les contrats, éventuellement filtrés."""
        requete = select(Contrat).order_by(Contrat.id)
        if non_signes:
            requete = requete.where(Contrat.signe.is_(False))
        if non_payes:
            requete = requete.where(Contrat.montant_restant > 0)
        return list(self.session.scalars(requete))


class EvenementRepository(Repository):
    """Requêtes sur les événements."""

    modele = Evenement

    def lister(
        self, sans_support: bool = False, support_id: int | None = None
    ) -> list[Evenement]:
        """Les événements par date de début, éventuellement filtrés."""
        requete = select(Evenement).order_by(Evenement.date_debut)
        if sans_support:
            requete = requete.where(Evenement.support_id.is_(None))
        if support_id is not None:
            requete = requete.where(Evenement.support_id == support_id)
        return list(self.session.scalars(requete))


class CollaborateurRepository(Repository):
    """Requêtes sur les collaborateurs."""

    modele = Collaborateur

    def lister(self) -> list[Collaborateur]:
        """Ordre des collaborateur par ID"""
        return list(
            self.session.scalars(select(Collaborateur).order_by(Collaborateur.id))
        )

    def trouver_par_email(self, email: str) -> Collaborateur | None:
        """Email du collaborateur ou None"""
        return self.session.scalars(
            select(Collaborateur).where(Collaborateur.email == email)
        ).one_or_none()

    def trouver_par_numero(self, numero: str) -> Collaborateur | None:
        """numero d'employé du collaborateur ou none"""
        return self.session.scalars(
            select(Collaborateur).where(Collaborateur.numero_employe == numero)
        ).one_or_none()


class RoleRepository(Repository):
    """Requete sur les rôles"""

    modele = Role

    def trouver_par_nom(self, nom: str) -> Role | None:
        """Role qui porte ce nom ou None"""
        return self.session.scalars(select(Role).where(Role.nom == nom)).one_or_none()
