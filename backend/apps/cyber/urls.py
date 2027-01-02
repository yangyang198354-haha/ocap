from . import kb_lab
from django.urls import path

from . import views, kb_admin, kb_governance

urlpatterns = [
    path("admin/cyber/documents/<int:document_id>/governance", kb_governance.Governance.as_view()),
    path("admin/cyber/knowledge/lab", kb_lab.Lab.as_view()),
    path("admin/cyber/knowledge/lab/<uuid:question_id>", kb_lab.Run.as_view()),
    path("admin/cyber/knowledge/inspect", kb_admin.Inspect.as_view()),
    path("admin/cyber/documents/<int:document_id>/history", kb_admin.History.as_view()),
    path("admin/cyber/knowledge/overview", kb_admin.Overview.as_view()),
    path("admin/cyber/knowledge/tasks", kb_admin.IngestTasks.as_view()),
    path("admin/cyber/knowledge/retrieve", kb_admin.TestRetrieval.as_view()),
    path("admin/cyber/knowledge/bulk", kb_admin.Bulk.as_view()),
    path("admin/cyber/documents/<int:document_id>/<str:mode>/content", kb_admin.DocumentContent.as_view()),
    path('cyber/meditations', views.Meditations.as_view()),
    path('cyber/meditations/<uuid:meditation_id>', views.Meditations.as_view()),
    path("admin/cyber/provider-config/check", views.ProviderCheck.as_view()),
    path("admin/cyber/documents", views.Documents.as_view()),
    path("admin/cyber/documents/<int:document_id>", views.Documents.as_view()),
    path("admin/cyber/documents/<int:document_id>/rename", views.DocumentRename.as_view()),
    path("admin/cyber/documents/<int:document_id>/move", views.DocumentMove.as_view()),
    path("admin/cyber/folders", views.Folders.as_view()),
    path("admin/cyber/folders/<int:folder_id>", views.FolderDetail.as_view()),
    path("cyber/capabilities", views.Capabilities.as_view()),
    path("cyber/transcriptions", views.Transcriptions.as_view()),
    path("cyber/inquiries", views.Inquiries.as_view()),
    path("cyber/inquiries/<uuid:inquiry_id>/response", views.ResponseStream.as_view()),
    path("cyber/inquiries/<uuid:inquiry_id>/disconnect", views.Disconnect.as_view()),
    path("admin/cyber/audits", views.Audits.as_view()),
    path("admin/cyber/audits/<uuid:question_id>", views.Audits.as_view()),
    path("admin/cyber/audits/<uuid:question_id>/review", views.Review.as_view()),
    path("admin/cyber/provider-config/restart", views.Restart.as_view()),
    path("admin/cyber/provider-config", views.ProviderConfig.as_view()),
    path("admin/cyber/feature-config", views.FeatureConfig.as_view()),
    path("admin/cyber/services/status", views.ServicesStatus.as_view()),
]
