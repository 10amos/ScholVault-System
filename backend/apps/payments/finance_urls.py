from django.urls import path

from apps.ledger.views import FinancialAdjustmentView, JournalReversalView
from apps.payments.finance_views import (
    FinanceOverviewView,
    FinanceReportExportView,
    FinanceReportView,
)

app_name = "finance"

urlpatterns = [
    path("overview/", FinanceOverviewView.as_view(), name="overview"),
    path(
        "journals/<uuid:journal_id>/reverse/",
        JournalReversalView.as_view(),
        name="reverse-journal",
    ),
    path(
        "adjustments/",
        FinancialAdjustmentView.as_view(),
        name="adjustments",
    ),
    path(
        "reports/<slug:report_type>/",
        FinanceReportView.as_view(),
        name="report",
    ),
    path(
        "reports/<slug:report_type>/export/",
        FinanceReportExportView.as_view(),
        name="report-export",
    ),
]
