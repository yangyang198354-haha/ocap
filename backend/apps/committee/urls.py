from django.urls import path

from .views import (
    AdminCommitteeConfigView, AdminOwnerCandidatesView, AdminOwnerSearchView, AdminSeatDetailView,
    AdminSeatListCreateView,
)

urlpatterns = [
    path("admin/committee/seats", AdminSeatListCreateView.as_view()),
    path("admin/committee/seats/preview", AdminSeatListCreateView.as_view(preview=True)),
    path("admin/committee/seats/<int:seat_id>", AdminSeatDetailView.as_view()),
    path("admin/committee/owner-candidates", AdminOwnerCandidatesView.as_view()),
    path("admin/committee/owner-search", AdminOwnerSearchView.as_view()),
    path("admin/committee/config", AdminCommitteeConfigView.as_view()),
]
