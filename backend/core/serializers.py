"""Serializers réutilisables du socle partagé."""

from __future__ import annotations

from rest_framework import serializers

__all__ = ["EmptySerializer", "StandardModelSerializer"]


class EmptySerializer(serializers.Serializer):
    """Serializer sans champ, utile pour documenter une action POST."""


class StandardModelSerializer(serializers.ModelSerializer):
    """Base des serializers de modèle du projet.

    * ``id`` est en lecture seule ;
    * les messages d'erreur par défaut sont en français.
    """

    default_error_messages = {
        "required": "Ce champ est obligatoire.",
        "blank": "Ce champ ne peut pas être vide.",
        "null": "Ce champ ne peut pas être nul.",
        "invalid": "Valeur invalide.",
        "does_not_exist": "L'objet référencé n'existe pas.",
        "unique": "Cette valeur existe déjà.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "id" in self.fields:
            self.fields["id"].read_only = True
