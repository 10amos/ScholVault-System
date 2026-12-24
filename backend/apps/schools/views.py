from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import AcademicSession, Term
from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.audit.models import AuditLog
from apps.core.permissions import (
    IsFinancialStaff,
    IsPlatformSuperAdmin,
    IsSchoolAdministrator,
    IsSchoolMember,
)
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.invoices.models import Invoice
from apps.parents.models import Parent
from apps.schools.models import School, SchoolSettings
from apps.schools.serializers import (
    PlatformSchoolOnboardSerializer,
    SchoolProfileSerializer,
    SchoolSerializer,
    SchoolSettingsSerializer,
    WritableSchoolSettingsSerializer,
)
from apps.schools.services import (
    create_school,
    update_school,
    update_school_settings,
)
from apps.students.models import Student


class SchoolViewSet(TenantScopedReadOnlyViewSet):
    queryset = School.objects.all()
    serializer_class = SchoolSerializer

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        if school is not None:
            return School.objects.filter(pk=school.pk)
        return School.objects.for_user(self.request.user)


class PlatformSchoolOnboardView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformSuperAdmin]

    def post(self, request):
        serializer = PlatformSchoolOnboardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            school = create_school(
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            raise ValidationError(detail) from exc
        return Response(
            SchoolProfileSerializer(school).data,
            status=status.HTTP_201_CREATED,
        )


class SchoolSettingsViewSet(TenantScopedReadOnlyViewSet):
    queryset = SchoolSettings.objects.select_related("school")
    serializer_class = SchoolSettingsSerializer
    permission_classes = [IsSchoolAdministrator]


class SchoolProfileView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolMember]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        school = get_active_school(request)
        return Response(SchoolProfileSerializer(school).data)

    def patch(self, request):
        self.check_admin(request)
        school = get_active_school(request)
        serializer = SchoolProfileSerializer(
            school,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_school(
                school.pk,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(SchoolProfileSerializer(updated).data)

    @staticmethod
    def check_admin(request):
        if request.user.is_superuser:
            return
        school = get_active_school(request)
        if not request.user.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        ).exists():
            raise PermissionDenied("Only school administrators can update the profile.")


class SchoolSettingsView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def get(self, request):
        school = get_active_school(request)
        settings_record = SchoolSettings.objects.get(school=school)
        return Response(WritableSchoolSettingsSerializer(settings_record).data)

    def patch(self, request):
        school = get_active_school(request)
        current = SchoolSettings.objects.get(school=school)
        serializer = WritableSchoolSettingsSerializer(
            current,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_school_settings(
                school=school,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(WritableSchoolSettingsSerializer(updated).data)


class SchoolDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsFinancialStaff]

    def get(self, request):
        school = get_active_school(request)
        today = timezone.localdate()
        invoice_scope = Invoice.objects.filter(school=school).exclude(
            status=Invoice.Status.CANCELLED
        )
        current_session = AcademicSession.objects.filter(
            school=school,
            is_current=True,
        ).first()
        current_term = (
            Term.objects.filter(
                school=school,
                start_date__lte=today,
                end_date__gte=today,
            )
            .order_by("start_date")
            .first()
        )
        members = SchoolMembership.objects.filter(school=school, is_active=True)
        recent_activity = AuditLog.objects.filter(school=school).select_related("user")[
            :10
        ]
        outstanding = invoice_scope.filter(
            status__in=[
                Invoice.Status.ISSUED,
                Invoice.Status.PARTIALLY_PAID,
                Invoice.Status.OVERDUE,
            ]
        ).aggregate(
            count=Count("id"),
            balance=Sum("balance_due"),
        )
        return Response(
            {
                "school": SchoolProfileSerializer(school).data,
                "counts": {
                    "students": Student.objects.filter(school=school).count(),
                    "parents": Parent.objects.filter(school=school).count(),
                    "teachers": members.filter(
                        role=SchoolMembership.Role.TEACHER
                    ).count(),
                    "invoices": invoice_scope.count(),
                    "outstanding_invoices": outstanding["count"] or 0,
                    "outstanding_balance": outstanding["balance"] or 0,
                },
                "active_academic_session": (
                    {"id": str(current_session.pk), "name": current_session.name}
                    if current_session
                    else None
                ),
                "current_term": (
                    {"id": str(current_term.pk), "name": current_term.name}
                    if current_term
                    else None
                ),
                "recent_activity": [
                    {
                        "id": str(event.pk),
                        "action": event.action,
                        "entity_type": event.entity_type,
                        "created_at": event.created_at,
                        "user": (
                            event.user.get_full_name() or event.user.email
                            if event.user
                            else None
                        ),
                    }
                    for event in recent_activity
                ],
            }
        )
