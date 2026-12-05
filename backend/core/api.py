"""Centre de notifications : chaque compte ne voit que les siennes."""
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(
        source="event.title", read_only=True, default=None
    )
    type_label = serializers.CharField(
        source="get_type_display", read_only=True
    )

    class Meta:
        model = Notification
        fields = [
            "id", "type", "type_label", "title", "message",
            "event", "event_title", "is_read", "created_at",
        ]


def own(request):
    return Notification.objects.filter(user=request.user)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def notification_list(request):
    items = own(request).select_related("event")[:100]
    response = Response({
        "unread_count": own(request).filter(is_read=False).count(),
        "results": NotificationSerializer(items, many=True).data,
    })
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_read(request, pk):
    item = get_object_or_404(own(request), pk=pk)
    if not item.is_read:
        item.is_read = True
        item.read_at = timezone.now()
        item.save(update_fields=["is_read", "read_at"])
    return Response({"unread_count": own(request).filter(is_read=False).count()})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_all_read(request):
    own(request).filter(is_read=False).update(
        is_read=True, read_at=timezone.now()
    )
    return Response({"unread_count": 0})
