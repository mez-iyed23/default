"""Autorisation centralisée (P1).

Un utilisateur peut cumuler plusieurs rôles. Aucune décision d'autorisation ne
doit être prise dans un module métier : tout passe par
``authorization.services`` et ``authorization.permissions``.
"""
