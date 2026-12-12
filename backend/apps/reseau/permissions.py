"""Permissions du module réseau : lecture pour tout compte actif, écriture réservée à la gestion."""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.permissions import IsAdminOrGestionnaire


class LectureAuthentifieeEcritureGestion(BasePermission):
    """GET/HEAD/OPTIONS : tout utilisateur authentifié et actif (Livreur compris).

    POST/PUT/PATCH/DELETE : Administrateur ou Gestionnaire logistique uniquement.
    Anonyme -> 401, Livreur en écriture -> 403 (gérés par le gestionnaire d'erreurs DRF).
    """

    def has_permission(self, request, view) -> bool:
        if request.method in SAFE_METHODS:
            user = request.user
            return bool(user and user.is_authenticated and user.is_active)
        return IsAdminOrGestionnaire().has_permission(request, view)