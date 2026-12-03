from rest_framework import serializers

from access_control.permissions import role_principal

from .models import ForumMessage, ForumThread


class ForumMessageSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.CharField(source="auteur.username", read_only=True)
    auteur_role = serializers.SerializerMethodField()

    class Meta:
        model = ForumMessage
        fields = (
            "id",
            "auteur_nom",
            "auteur_role",
            "contenu",
            "est_reponse_enseignant",
            "created_at",
        )

    def get_auteur_role(self, obj):
        return role_principal(obj.auteur)


class ForumThreadSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.CharField(source="auteur.username", read_only=True)
    auteur_role = serializers.SerializerMethodField()
    module_code = serializers.CharField(source="module.code", read_only=True)
    reponses = ForumMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ForumThread
        fields = (
            "id",
            "module",
            "module_code",
            "auteur_nom",
            "auteur_role",
            "titre",
            "contenu",
            "est_resolu",
            "created_at",
            "reponses",
        )

    def get_auteur_role(self, obj):
        return role_principal(obj.auteur)


class ForumThreadCreateSerializer(serializers.Serializer):
    titre = serializers.CharField(max_length=255)
    contenu = serializers.CharField()


class ForumMessageCreateSerializer(serializers.Serializer):
    contenu = serializers.CharField()


class ForumResoluSerializer(serializers.Serializer):
    est_resolu = serializers.BooleanField(required=False, default=True)
