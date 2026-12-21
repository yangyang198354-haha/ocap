from django.urls import path

from .categories import AdminCategoryView, CategoryListView
from .views import (AccountSummaryView, AdminAccountDetailView, AdminAccountListView,
                    HistoricalExpenseBatchDetailView, HistoricalExpenseBatchListView,
                    HistoricalExpenseBatchVoidView, HistoricalExpenseBatchWithdrawView,
                    HistoricalExpenseImportView, HistoricalExpenseTemplateView,
                    LedgerReportDetailView, LedgerReportGenerateView, LedgerReportListView, PublicEntryListView)

urlpatterns = [
    path("ledger/categories", CategoryListView.as_view()),
    path("admin/ledger/categories", AdminCategoryView.as_view(http_method_names=["get", "post", "options"])),
    path("admin/ledger/categories/<int:category_id>", AdminCategoryView.as_view(http_method_names=["patch", "options"])),
    path("ledger/entries", PublicEntryListView.as_view()),
    path("ledger/accounts/summary", AccountSummaryView.as_view()),
    path("ledger/reports", LedgerReportListView.as_view()),
    path("ledger/reports/generate", LedgerReportGenerateView.as_view()),
    path("ledger/reports/<int:report_id>", LedgerReportDetailView.as_view()),
    path("admin/ledger/accounts", AdminAccountListView.as_view()),
    path("admin/ledger/accounts/<int:account_id>", AdminAccountDetailView.as_view()),
    path("admin/ledger/historical-expenses/template", HistoricalExpenseTemplateView.as_view()),
    path("admin/ledger/historical-expenses/preview", HistoricalExpenseImportView.as_view(preview=True)),
    path("admin/ledger/historical-expenses/import", HistoricalExpenseImportView.as_view()),
    path("admin/ledger/historical-expenses/batches", HistoricalExpenseBatchListView.as_view()),
    path("admin/ledger/historical-expenses/batches/<int:batch_id>", HistoricalExpenseBatchDetailView.as_view()),
    path("admin/ledger/historical-expenses/batches/<int:batch_id>/void", HistoricalExpenseBatchVoidView.as_view()),
    path("admin/ledger/historical-expenses/batches/<int:batch_id>/withdraw",
         HistoricalExpenseBatchWithdrawView.as_view()),
]
