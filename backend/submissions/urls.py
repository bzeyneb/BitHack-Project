
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PublicCallForPapersViewSet
from .views import (
    SubmissionViewSet,
    CommitteeSubmissionViewSet,
    ReviewerAssignmentViewSet
)
from .views import SubmissionInstitutionViewSet

router = DefaultRouter()

router.register(
    r"submissions",
    SubmissionViewSet,
    basename="submission"
)

router.register(
    r"committee/submissions",
    CommitteeSubmissionViewSet,
    basename="committee-submission"
)

router.register(
    r"reviewer/assignments",
    ReviewerAssignmentViewSet,
    basename="reviewer-assignment"
)

router.register(
    r"call-for-papers",
    PublicCallForPapersViewSet,
    basename="call-for-papers"
)

router.register(
    r"submission-institutions",
    SubmissionInstitutionViewSet,
    basename="submission-institution"
)

urlpatterns = [
    path("", include(router.urls)),
]
