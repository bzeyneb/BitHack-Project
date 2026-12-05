
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, BadZipFile

from rest_framework import serializers

from .models import EventDocument


# ==========================================
# DOCUMENT METADATA SERIALIZER
# ==========================================

class EventDocumentSerializer(serializers.ModelSerializer):

    category_label = serializers.CharField(
        source="get_category_display",
        read_only=True
    )

    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EventDocument

        fields = [
            "id",
            "event",
            "original_name",
            "category",
            "category_label",
            "mime_type",
            "file_size",
            "uploaded_by",
            "uploaded_by_name",
            "uploaded_at",
        ]

        read_only_fields = fields

    def get_uploaded_by_name(self, obj):
        return (
            obj.uploaded_by.get_full_name().strip()
            or obj.uploaded_by.username
        )


# ==========================================
# DOCUMENT UPLOAD SERIALIZER
# ==========================================

class EventDocumentUploadSerializer(serializers.Serializer):

    file = serializers.FileField(
        allow_empty_file=False,
        max_length=255
    )

    category = serializers.ChoiceField(
        choices=EventDocument.Category.choices,
        default=EventDocument.Category.DOSSIER
    )

    ALLOWED_TYPES = {
        ".pdf": "application/pdf",
        ".doc": "application/msword",
        ".docx": (
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
    }

    def validate_file(self, file):

        # 1. Vérifier la taille

        if file.size <= 0:
            raise serializers.ValidationError(
                "Le fichier est vide."
            )

        if file.size > EventDocument.MAX_FILE_SIZE:
            raise serializers.ValidationError(
                "La taille maximale autorisée est de 10 Mo."
            )

        # 2. Vérifier l'extension

        filename = Path(
            file.name.replace("\\", "/")
        ).name

        if any(ord(char) < 32 for char in filename):
            raise serializers.ValidationError(
                "Le nom du fichier est invalide."
            )

        extension = Path(filename).suffix.lower()

        if extension not in self.ALLOWED_TYPES:
            raise serializers.ValidationError(
                "Seuls les fichiers PDF, DOC et DOCX "
                "sont autorisés."
            )

        # 3. Lire le contenu binaire

        file.seek(0)

        content = file.read(
            EventDocument.MAX_FILE_SIZE + 1
        )

        file.seek(0)

        if not content or len(content) > EventDocument.MAX_FILE_SIZE:
            raise serializers.ValidationError(
                "La taille du fichier est invalide."
            )

        # 4. Vérifier la signature PDF

        if extension == ".pdf":

            if not content.startswith(b"%PDF-"):
                raise serializers.ValidationError(
                    "Le fichier ne possède pas "
                    "une signature PDF valide."
                )

        # 5. Vérifier la signature DOC

        elif extension == ".doc":

            ole_signature = bytes.fromhex(
                "D0CF11E0A1B11AE1"
            )

            if not content.startswith(ole_signature):
                raise serializers.ValidationError(
                    "Le fichier DOC est invalide."
                )

        # 6. Vérifier la structure DOCX

        elif extension == ".docx":

            try:
                with ZipFile(BytesIO(content)) as archive:

                    entries = archive.infolist()

                    if len(entries) > 2000:
                        raise serializers.ValidationError(
                            "Le document contient trop de fichiers internes."
                        )

                    total_size = sum(
                        entry.file_size for entry in entries
                    )

                    if total_size > 50 * 1024 * 1024:
                        raise serializers.ValidationError(
                            "Le contenu décompressé est trop volumineux."
                        )

                    names = set(archive.namelist())

                    required = {
                        "[Content_Types].xml",
                        "_rels/.rels",
                        "word/document.xml",
                    }

                    if not required.issubset(names):
                        raise serializers.ValidationError(
                            "Le fichier n'est pas un document Word valide."
                        )

                    if any(
                        name.lower().endswith("vbaproject.bin")
                        for name in names
                    ):
                        raise serializers.ValidationError(
                            "Les documents contenant des macros "
                            "ne sont pas autorisés."
                        )

                    if any(
                        entry.flag_bits & 1
                        for entry in entries
                    ):
                        raise serializers.ValidationError(
                            "Les documents chiffrés ne sont pas autorisés."
                        )

            except (BadZipFile, OSError, ValueError):
                raise serializers.ValidationError(
                    "Le fichier DOCX est corrompu ou invalide."
                )

        return file

    # ==========================================
    # STOCKAGE DANS POSTGRESQL
    # ==========================================

    def create(self, validated_data):

        file = validated_data.pop("file")

        filename = Path(
            file.name.replace("\\", "/")
        ).name

        extension = Path(filename).suffix.lower()

        file.seek(0)
        content = file.read()

        return EventDocument.objects.create(
            original_name=filename,
            content=content,
            mime_type=self.ALLOWED_TYPES[extension],
            file_size=len(content),
            **validated_data
        )
