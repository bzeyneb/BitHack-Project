from django.db.models import (
    OuterRef,
    Exists,
    Prefetch,
    Q,
    Subquery,
    F,
)
from django.utils import timezone

from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import Event, CommitteeMember, Validation
from .public_serializers import PublicEventSerializer


class PublicEventViewSet(viewsets.ReadOnlyModelViewSet):

    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PublicEventSerializer
    lookup_field = "slug"

    def get_queryset(self):

        now = timezone.now()

        # Dernière décision enregistrée

        latest_validation = Validation.objects.filter(
            event_id=OuterRef("pk")
        ).order_by(
            "-created_at",
            "-pk"
        )

        queryset = Event.objects.filter(
            status=Event.Status.PUBLISHED,
            published_at__lte=now
        ).annotate(
            final_level=Subquery(
                latest_validation.values("level")[:1]
            ),
            final_decision=Subquery(
                latest_validation.values("decision")[:1]
            ),
            final_decision_at=Subquery(
                latest_validation.values("created_at")[:1]
            )
        ).filter(
            final_decision="APPROVED",
            final_decision_at__lte=F("published_at")
        ).filter(
            Q(final_decision_at__gte=F("submitted_at")) |
            Q(submitted_at__isnull=True, scope="")
        )

        # Validation finale selon le circuit

        queryset = queryset.filter(

            # Manifestations locales hors rectorat

            Q(
                scope="LOCAL",
                institution__type__in=[
                    "DEPARTMENT",
                    "LABORATORY",
                    "FACULTY"
                ],
                final_level="N2"
            )

            |

            # Manifestations nationales / internationales

            Q(
                scope__in=["NATIONAL", "INTERNATIONAL"],
                institution__type__in=[
                    "DEPARTMENT",
                    "LABORATORY",
                    "FACULTY",
                    "UNIVERSITY"
                ],
                final_level="N3"
            )

            |

            # Manifestations locales du rectorat

            Q(
                scope="LOCAL",
                institution__type="UNIVERSITY",
                final_level="N3"
            )

            |

            # Compatibilité avec les anciennes publications

            Q(
                scope="",
                final_level="N3"
            )

        ).select_related(
            "organizer",
            "institution"
        ).prefetch_related(
            "themes",

            Prefetch(
                "committee_members",

                queryset=CommitteeMember.objects.filter(
                    invitation_status=(
                        CommitteeMember.InvitationStatus.ACCEPTED
                    )
                ).select_related(
                    "user",
                    "user__profile",
                    "affiliation"
                ).order_by(
                    "role",
                    "user__last_name",
                    "user__first_name"
                ),

                to_attr="public_committee"
            )
        )

        # Vérifier les approbations intermédiaires de la soumission courante.
        for level, required in (
            ("N1", Q(institution__type="DEPARTMENT")),
            ("N4", Q(institution__type="LABORATORY")),
            ("N2", Q(institution__type__in=["DEPARTMENT", "LABORATORY", "FACULTY"], scope__in=["NATIONAL", "INTERNATIONAL"])),
        ):
            approval = Validation.objects.filter(
                event_id=OuterRef("pk"), level=level, decision="APPROVED",
                created_at__gte=OuterRef("submitted_at"),
                created_at__lte=OuterRef("published_at"),
            )
            queryset = queryset.filter(Q(scope="") | ~required | Exists(approval))
        rejection = Validation.objects.filter(
            event_id=OuterRef("pk"), decision="REJECTED",
            created_at__gte=OuterRef("submitted_at"),
        )
        queryset = queryset.filter(Q(scope="") | ~Exists(rejection))

        # Recherche et filtres du catalogue

        if self.action == "list":

            search = self.request.query_params.get(
                "search", ""
            ).strip()

            event_type = self.request.query_params.get(
                "event_type", ""
            ).strip()

            submission_status = self.request.query_params.get(
                "submission_status", ""
            ).strip()

            scope = self.request.query_params.get(
                "scope", ""
            ).strip()

            event_format = self.request.query_params.get(
                "format", ""
            ).strip()

            if search:

                queryset = queryset.filter(
                    Q(title__icontains=search) |
                    Q(description__icontains=search) |
                    Q(objectives__icontains=search) |
                    Q(location__icontains=search) |
                    Q(institution__name__icontains=search) |
                    Q(themes__name__icontains=search)
                ).distinct()

            if event_type:
                queryset = queryset.filter(
                    event_type=event_type
                )

            if scope:
                queryset = queryset.filter(
                    scope=scope
                )

            if event_format:
                queryset = queryset.filter(
                    format=event_format
                )

            if submission_status == "OPEN":

                queryset = queryset.filter(
                    submission_start__lte=now,
                    submission_deadline__gte=now
                )

            elif submission_status == "UPCOMING":

                queryset = queryset.filter(
                    submission_start__gt=now,
                    submission_deadline__isnull=False
                )

            elif submission_status == "CLOSED":

                queryset = queryset.filter(
                    submission_start__isnull=False,
                    submission_deadline__lt=now
                )

            elif submission_status == "NOT_CONFIGURED":

                queryset = queryset.filter(
                    Q(submission_start__isnull=True) |
                    Q(submission_deadline__isnull=True)
                )

        return queryset.order_by(
            "start_date",
            "-published_at",
            "id"
        )