from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsFinancialStaff, IsSchoolMember
from apps.fees.models import FeeCategory, FeeStructure
from apps.fees.serializers import (
    FeeCategorySerializer,
    FeeCategoryWriteSerializer,
    FeeStructureSerializer,
    FeeStructureWriteSerializer,
)
from apps.fees.services import (
    archive_fee_structure,
    create_fee_category,
    create_fee_structure,
    revise_fee_structure,
    update_fee_category,
)


class FeeCategoryViewSet(ModelViewSet):
    queryset = FeeCategory.objects.select_related("school")
    serializer_class = FeeCategorySerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsFinancialStaff]
            if self.action in {"create", "update", "partial_update"}
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = self.queryset
        if school is not None:
            queryset = queryset.filter(school=school)
        if self.request.query_params.get("active") == "true":
            queryset = queryset.filter(is_active=True)
        elif self.request.query_params.get("active") == "false":
            queryset = queryset.filter(is_active=False)
        return queryset

    def get_serializer_class(self):
        return (
            FeeCategoryWriteSerializer
            if self.action in {"create", "update", "partial_update"}
            else FeeCategorySerializer
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            category = create_fee_category(
                school=get_active_school(request),
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            FeeCategorySerializer(category).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        category = self.get_object()
        serializer = self.get_serializer(
            category,
            data=request.data,
            partial=kwargs.pop("partial", False),
        )
        serializer.is_valid(raise_exception=True)
        try:
            category = update_fee_category(
                category_id=category.pk,
                school=category.school,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(FeeCategorySerializer(category).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Fee categories cannot be deleted; deactivate them.")


class FeeStructureViewSet(ModelViewSet):
    queryset = FeeStructure.objects.select_related(
        "school",
        "academic_session",
        "term",
        "class_level",
        "fee_category",
    )
    serializer_class = FeeStructureSerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsFinancialStaff]
            if self.action in {"create", "update", "partial_update", "archive"}
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = self.queryset
        if school is not None:
            queryset = queryset.filter(school=school)
        for field in ("academic_session", "term", "class_level", "fee_category"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{f"{field}_id": value})
        active = self.request.query_params.get("active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return queryset

    def get_serializer_class(self):
        return (
            FeeStructureWriteSerializer
            if self.action in {"create", "update", "partial_update"}
            else FeeStructureSerializer
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            structure = create_fee_structure(
                school=get_active_school(request),
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            FeeStructureSerializer(structure).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        structure = self.get_object()
        serializer = self.get_serializer(
            structure,
            data=request.data,
            partial=kwargs.pop("partial", False),
        )
        serializer.is_valid(raise_exception=True)
        changes = dict(serializer.validated_data)
        effective_from = changes.pop("effective_from", None)
        if effective_from is None:
            raise ValidationError(
                {"effective_from": "Provide the date the revised fee takes effect."}
            )
        try:
            revised = revise_fee_structure(
                structure_id=structure.pk,
                school=structure.school,
                actor=request.user,
                effective_from=effective_from,
                **changes,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(FeeStructureSerializer(revised).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        structure = self.get_object()
        try:
            structure = archive_fee_structure(
                structure_id=structure.pk,
                school=structure.school,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(FeeStructureSerializer(structure).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Fee structures cannot be deleted; archive them.")
