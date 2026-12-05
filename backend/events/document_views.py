
from django.db import transaction
from django.http import HttpResponse
from django.utils.http import content_disposition_header
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.decorators import (
    api_view,
    permission_classes,
    parser_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, NotFound

from .models import Event, EventDocument
from .permissions import IsEventOrganizer
from .serializers import get_validation_route
from .views import validator_entity

from .document_serializers import (
    EventDocumentSerializer,
    EventDocumentUploadSerializer,
)


# ==========================================
# DOCUMENT ACCESS PERMISSIONS
# ==========================================

def can_manage_documents(user, event):

    if not user.is_authenticated or not user.is_active:
        return False

    profile = getattr(user, "profile", None)

    if not profile or profile.is_external:
        return False

    if not profile.institution_id:
        return False

    if profile.institution_id != event.institution_id:
        return False

    roles = ["A2", "N1", "N2", "N3", "N4"]

    return (
        event.organizer_id == user.id
        and user.groups.filter(name__in=roles).exists()
    )


def can_read_documents(user, event):

    if can_manage_documents(user, event):
        return True

    if not user.is_authenticated or not user.is_active:
        return False

    profile = getattr(user, "profile", None)

    if not profile or profile.is_external:
        return False

    if not profile.institution_id:
        return False

    route = get_validation_route(event)

    # Seul le validateur du niveau actuellement
    # concerné peut consulter le dossier.

    for level in route:

        if event.status != f"PENDING_{level}":
            continue

        if not user.groups.filter(name=level).exists():
            continue

        entity = validator_entity(event, level)

        if entity and entity.id == profile.institution_id:
            return True

    return False


def require_document_access(user, event):

    if not can_read_documents(user, event):
        raise NotFound("Dossier introuvable.")


# ==========================================
# LIST AND UPLOAD DOCUMENTS
# ==========================================

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def event_documents(request, event_id):

    # ======================================
    # GET — Liste des documents
    # ======================================

    if request.method == "GET":

        event = get_object_or_404(Event, pk=event_id)

        require_document_access(request.user, event)

        documents = (
            EventDocument.objects
            .filter(event=event)
            .select_related("uploaded_by")
            .defer("content")
        )

        serializer = EventDocumentSerializer(
            documents,
            many=True
        )

        return Response(serializer.data)

    # ======================================
    # POST — Ajouter un document
    # ======================================

    with transaction.atomic():

        event = get_object_or_404(
            Event.objects.select_for_update(),
            pk=event_id
        )

        if not can_manage_documents(request.user, event):
            raise NotFound("Dossier introuvable.")

        if event.status != Event.Status.DRAFT:
            return Response(
                {
                    "detail": (
                        "Les documents peuvent uniquement "
                        "être ajoutés à un brouillon."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        if event.event_documents.count() >= EventDocument.MAX_DOCUMENTS:
            return Response(
                {
                    "detail": (
                        "Vous pouvez ajouter au maximum "
                        "5 documents par manifestation."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = EventDocumentUploadSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        document = serializer.save(
            event=event,
            uploaded_by=request.user
        )

        return Response(
            {
                "message": "Document ajouté avec succès.",
                "document": EventDocumentSerializer(
                    document
                ).data
            },
            status=status.HTTP_201_CREATED
        )


# ==========================================
# DOWNLOAD OR PREVIEW DOCUMENT
# ==========================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_event_document(
    request,
    event_id,
    document_id
):

    event = get_object_or_404(
        Event,
        pk=event_id
    )

    require_document_access(request.user, event)

    document = get_object_or_404(
        EventDocument,
        pk=document_id,
        event=event
    )

    # Les PDF peuvent être affichés dans le navigateur.
    # Les fichiers Word sont toujours téléchargés.

    preview = (
        request.query_params.get("preview") == "1"
        and document.mime_type == "application/pdf"
    )

    response = HttpResponse(
        bytes(document.content),
        content_type=document.mime_type
    )

    response["Content-Disposition"] = (
        content_disposition_header(
            not preview,
            document.original_name
        )
    )

    response["Content-Length"] = len(document.content)

    response["X-Content-Type-Options"] = "nosniff"

    response["Cache-Control"] = "private, no-store"

    response["Content-Security-Policy"] = (
        "sandbox; default-src 'none'"
    )

    response["Referrer-Policy"] = "no-referrer"

    return response


# ==========================================
# DELETE DOCUMENT
# ==========================================

@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_event_document(
    request,
    event_id,
    document_id
):

    with transaction.atomic():

        event = get_object_or_404(
            Event.objects.select_for_update(),
            pk=event_id
        )

        if not can_manage_documents(request.user, event):
            raise NotFound("Dossier introuvable.")

        if event.status != Event.Status.DRAFT:
            return Response(
                {
                    "detail": (
                        "Impossible de supprimer un document "
                        "après la soumission du dossier."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        document = get_object_or_404(
            EventDocument.objects.defer("content"),
            pk=document_id,
            event=event
        )

        document.delete()

        return Response(
            {
                "message": "Document supprimé avec succès."
            },
            status=status.HTTP_200_OK
        )
