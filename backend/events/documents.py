"""Documents scientifiques joints a une proposition (PDF, DOC, DOCX)."""
import os
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import (
    api_view, parser_classes, permission_classes,
)
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import AuditLog
from core.notifications import validators_for

from .models import Event, EventDocument

MAX_SIZE = 10 * 1024 * 1024
MAX_DOCUMENTS = 10
# extension -> premiers octets attendus
SIGNATURES = {
    ".pdf": b"%PDF-",
    ".doc": b"\xd0\xcf\x11\xe0",
    ".docx": b"PK\x03\x04",
}
LEVELS = {"PENDING_N1": "N1", "PENDING_N2": "N2", "PENDING_N3": "N3"}


def row(document):
    return {
        "id": document.id,
        "name": document.original_name,
        "size": document.size,
        "url": f"/api/m1/events/{document.event_id}/documents/{document.id}/",
    }


def can_read(user, event):
    """Organisateur, validateurs passes et validateur du niveau en attente."""
    if event.organizer_id == user.id:
        return True
    if event.validations.filter(validator=user).exists():
        return True
    level = LEVELS.get(event.status)
    if level is None:
        return False
    if level == "N1":
        return user.groups.filter(Q(name="N1") | Q(name="N4")).exists() and (
            getattr(getattr(user, "profile", None), "institution_id", None)
            == event.institution_id
        )
    return validators_for(event, level).filter(pk=user.pk).exists()


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, file):
        extension = os.path.splitext(file.name)[1].lower()
        if extension not in SIGNATURES:
            raise serializers.ValidationError("Formats acceptés : PDF, DOC, DOCX.")
        if not 0 < file.size <= MAX_SIZE:
            raise serializers.ValidationError("Fichier vide ou supérieur à 10 Mo.")
        header = file.read(len(SIGNATURES[extension]))
        file.seek(0)
        if header != SIGNATURES[extension]:
            raise serializers.ValidationError(
                "Le contenu ne correspond pas à l'extension du fichier."
            )
        return file


def editable(event, user):
    if event.organizer_id != user.id:
        raise PermissionDenied("Seul l'organisateur gère les documents.")
    if event.status != Event.Status.DRAFT:
        raise serializers.ValidationError(
            "Les documents ne se modifient que sur un brouillon."
        )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@transaction.atomic
def documents(request, event_id):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id)
    if not can_read(request.user, event):
        raise NotFound("Manifestation introuvable.")
    if request.method == "GET":
        return Response([row(d) for d in event.documents.all()])
    editable(event, request.user)
    serializer = UploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    file = serializer.validated_data["file"]
    name = os.path.basename(file.name)[-200:]
    # Un meme fichier renvoye remplace l'ancien.
    for old in event.documents.filter(original_name=name):
        old.file.delete(save=False)
        old.delete()
    if event.documents.count() >= MAX_DOCUMENTS:
        raise serializers.ValidationError(f"{MAX_DOCUMENTS} documents au plus.")
    extension = os.path.splitext(name)[1].lower()
    document = EventDocument(
        event=event, original_name=name, size=file.size,
        uploaded_by=request.user,
    )
    document.file.save(f"{uuid4().hex}{extension}", ContentFile(file.read()))
    AuditLog.objects.create(
        actor=request.user, event=event, action=AuditLog.Action.CREATE,
        target_type="EventDocument", target_id=str(document.pk),
        details={"name": name},
    )
    return Response(row(document), status=201)


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def document(request, event_id, document_id):
    item = get_object_or_404(
        EventDocument.objects.select_related("event"),
        pk=document_id, event_id=event_id,
    )
    if not can_read(request.user, item.event):
        raise NotFound("Document introuvable.")
    if request.method == "DELETE":
        editable(item.event, request.user)
        item.file.delete(save=False)
        item.delete()
        return Response(status=204)
    response = FileResponse(
        item.file.open("rb"), as_attachment=True, filename=item.original_name
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
