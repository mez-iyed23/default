"""Pagination commune à toutes les listes de l'API.

Format de réponse standard DRF : ``{count, next, previous, results}``, avec un
paramètre ``page_size`` borné pour éviter qu'un client ne demande 10 000 lignes.
"""

from __future__ import annotations

from rest_framework.pagination import PageNumberPagination

__all__ = ["StandardPagination"]


class StandardPagination(PageNumberPagination):
    """Pagination par numéro de page, 20 éléments par défaut."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
