from django.urls import path

from . import views

urlpatterns = [
    path('cyber/sessions', views.Sessions.as_view()),
    path('cyber/sessions/<uuid:session_id>', views.Sessions.as_view()),
    path("admin/cyber/provider-config/check", views.ProviderCheck.as_view()),
    path("admin/cyber/documents", views.Documents.as_view()),
    path("admin/cyber/documents/<int:document_id>", views.Documents.as_view()),
    path("admin/cyber/documents/<int:document_id>/rename", views.DocumentRename.as_view()),
    path("admin/cyber/documents/<int:document_id>/move", views.DocumentMove.as_view()),
    path("admin/cyber/folders", views.Folders.as_view()),
    path("admin/cyber/folders/<int:folder_id>", views.FolderDetail.as_view()),
    path("cyber/capabilities", views.Capabilities.as_view()),
    path("cyber/transcriptions", views.Transcriptions.as_view()),
    path("cyber/questions", views.Questions.as_view()),
    path("cyber/questions/<uuid:question_id>/stream", views.Stream.as_view()),
    path("cyber/questions/<uuid:question_id>/cancel", views.Cancel.as_view()),
    path("admin/cyber/audits", views.Audits.as_view()),
    path("admin/cyber/audits/<uuid:question_id>", views.Audits.as_view()),
    path("admin/cyber/audits/<uuid:question_id>/review", views.Review.as_view()),
    path("admin/cyber/provider-config/restart", views.Restart.as_view()),
    path("admin/cyber/provider-config", views.ProviderConfig.as_view()),
    path("admin/cyber/feature-config", views.FeatureConfig.as_view()),
    path("admin/cyber/services/status", views.ServicesStatus.as_view()),
]
