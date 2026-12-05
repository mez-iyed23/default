"""Création d'une nouvelle version sans toucher aux précédentes (R-04)."""

import os

from django.db import transaction

from uploads.models import Resource
from uploads.validators import get_extension, validate_resource_file

from .models import ResourceVersion


@transaction.atomic
def creer_version(
    resource: Resource, fichier, uploaded_by, note_version: str = ""
) -> ResourceVersion:
    """Ajoute une version figée ; les fichiers déjà déposés restent intacts."""
    validate_resource_file(fichier)

    # Verrouille la ressource le temps d'attribuer le numéro suivant.
    resource = Resource.objects.select_for_update().get(pk=resource.pk)

    version = ResourceVersion(
        resource=resource,
        version_number=ResourceVersion.prochain_numero(resource.pk),
        fichier=fichier,
        nom_original=os.path.basename(fichier.name or ""),
        taille=fichier.size,
        extension=get_extension(fichier.name),
        uploaded_by=uploaded_by,
        note_version=(note_version or "").strip(),
    )
    version.save()
    return version
