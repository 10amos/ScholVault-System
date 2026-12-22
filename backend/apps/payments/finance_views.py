from django.http import Http404, HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.tenancy import get_active_school
from apps.core.permissions import IsFinancialStaff
from apps.payments.finance_services import (
    REPORT_TYPES,
    ReportLimitExceeded,
    csv_export,
    financial_overview,
    financial_report,
    validate_filters,
)


class FinanceAPIView(APIView):
    permission_classes = [IsAuthenticated, IsFinancialStaff]

    @staticmethod
    def scope_and_filters(request):
        school = get_active_school(request)
        try:
            filters = validate_filters(
                school=school,
                raw_filters=request.query_params,
            )
        except LookupError as exc:
            raise ValidationError(str(exc)) from exc
        return school, filters


class FinanceOverviewView(FinanceAPIView):
    def get(self, request):
        school, filters = self.scope_and_filters(request)
        return Response(financial_overview(school=school, filters=filters))


class FinanceReportView(FinanceAPIView):
    def get(self, request, report_type):
        if report_type not in REPORT_TYPES:
            raise Http404("Financial report not found.")
        school, filters = self.scope_and_filters(request)
        try:
            rows = financial_report(
                school=school,
                report_type=report_type,
                filters=filters,
            )
        except ReportLimitExceeded as exc:
            raise ValidationError(str(exc)) from exc
        return Response(
            {
                "report_type": report_type,
                "count": len(rows),
                "results": rows,
            }
        )


class FinanceReportExportView(FinanceAPIView):
    def get(self, request, report_type):
        if report_type not in REPORT_TYPES:
            raise Http404("Financial report not found.")
        school, filters = self.scope_and_filters(request)
        try:
            contents, _ = csv_export(
                school=school,
                report_type=report_type,
                filters=filters,
                user=request.user,
            )
        except ReportLimitExceeded as exc:
            raise ValidationError(str(exc)) from exc
        response = HttpResponse(contents, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="scholvault-{report_type}.csv"'
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response
