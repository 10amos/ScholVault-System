from decimal import Decimal

from rest_framework import serializers

from apps.academics.models import Class as AcademicClass
from apps.accounts.tenancy import get_active_school
from apps.collections.models import (
    CollectionAttempt,
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)


def _user_display_name(user):
    full_name = f"{user.first_name} {user.last_name}".strip()
    return full_name or user.email


class FeeCollectionPolicySerializer(serializers.ModelSerializer):
    applicable_classes = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=AcademicClass.objects.none(),
        required=False,
    )
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = FeeCollectionPolicy
        fields = (
            "id",
            "school",
            "name",
            "description",
            "academic_session",
            "term",
            "fee_category",
            "applicable_classes",
            "collection_start_date",
            "collection_due_date",
            "first_collection_date",
            "collection_frequency",
            "allow_partial_collection",
            "allow_installments",
            "maximum_retry_attempts",
            "retry_interval_days",
            "notification_enabled",
            "status",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "school", "created_by", "created_at", "updated_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            school = get_active_school(request)
            self.fields["academic_session"].queryset = self.fields[
                "academic_session"
            ].queryset.filter(school=school)
            self.fields["term"].queryset = self.fields["term"].queryset.filter(
                school=school
            )
            self.fields["fee_category"].queryset = self.fields[
                "fee_category"
            ].queryset.filter(school=school)
            self.fields["applicable_classes"].child_relation.queryset = (
                AcademicClass.objects.filter(school=school, is_active=True)
            )

    def validate(self, attrs):
        school = get_active_school(self.context["request"])
        instance = self.instance
        academic_session = attrs.get(
            "academic_session",
            getattr(instance, "academic_session", None),
        )
        term = attrs.get("term", getattr(instance, "term", None))
        category = attrs.get("fee_category", getattr(instance, "fee_category", None))
        start = attrs.get(
            "collection_start_date",
            getattr(instance, "collection_start_date", None),
        )
        due = attrs.get(
            "collection_due_date",
            getattr(instance, "collection_due_date", None),
        )
        first = attrs.get(
            "first_collection_date",
            getattr(instance, "first_collection_date", None),
        )
        if academic_session and academic_session.school_id != school.pk:
            raise serializers.ValidationError(
                {"academic_session": "Choose a session in the active school."}
            )
        if term and term.school_id != school.pk:
            raise serializers.ValidationError(
                {"term": "Choose a term in the active school."}
            )
        if category and category.school_id != school.pk:
            raise serializers.ValidationError(
                {"fee_category": "Choose a fee category in the active school."}
            )
        if (
            term
            and academic_session
            and term.academic_session_id != academic_session.pk
        ):
            raise serializers.ValidationError(
                {"term": "The term must belong to the selected academic session."}
            )
        if start and due and first:
            if not start <= first <= due:
                raise serializers.ValidationError(
                    {
                        "first_collection_date": (
                            "The first collection date must be within the collection "
                            "window."
                        )
                    }
                )
            if term and (start < term.start_date or due > term.end_date):
                raise serializers.ValidationError(
                    "The collection window must fall within the selected term."
                )
        if instance and instance.status != FeeCollectionPolicy.Status.DRAFT:
            changed_configuration = set(attrs) - {"status"}
            if changed_configuration:
                raise serializers.ValidationError(
                    "Collection settings cannot be edited after a policy is scheduled."
                )
        return attrs


class PaymentInstalmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentInstalment
        fields = (
            "id",
            "instalment_number",
            "amount_due",
            "amount_paid",
            "due_date",
            "status",
            "paid_at",
        )
        read_only_fields = fields


class ParentPaymentPlanSerializer(serializers.ModelSerializer):
    instalments = PaymentInstalmentSerializer(many=True, read_only=True)
    invoice_number = serializers.CharField(
        source="invoice.invoice_number", read_only=True
    )
    invoice_status = serializers.CharField(source="invoice.status", read_only=True)
    student_name = serializers.SerializerMethodField()
    parent_name = serializers.SerializerMethodField()
    policy_name = serializers.CharField(
        source="collection_policy.name", read_only=True
    )
    authorization_id = serializers.SerializerMethodField()
    authorization_status = serializers.SerializerMethodField()

    class Meta:
        model = ParentPaymentPlan
        fields = (
            "id",
            "school",
            "parent",
            "parent_name",
            "student",
            "student_name",
            "invoice",
            "invoice_number",
            "invoice_status",
            "collection_policy",
            "policy_name",
            "total_amount",
            "amount_paid",
            "outstanding_amount",
            "currency",
            "instalment_count",
            "frequency",
            "start_date",
            "end_date",
            "next_collection_date",
            "status",
            "authorization_id",
            "authorization_status",
            "instalments",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_student_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}".strip()

    def get_parent_name(self, obj):
        return _user_display_name(obj.parent.user)

    def _latest_authorization(self, obj):
        prefetched = getattr(obj, "_prefetched_objects_cache", {}).get(
            "authorizations"
        )
        if prefetched is not None:
            return prefetched[0] if prefetched else None
        return obj.authorizations.order_by("-authorization_date").first()

    def get_authorization_id(self, obj):
        auth = self._latest_authorization(obj)
        return str(auth.pk) if auth else None

    def get_authorization_status(self, obj):
        auth = self._latest_authorization(obj)
        return auth.authorization_status if auth else None


class CustomInstalmentSerializer(serializers.Serializer):
    due_date = serializers.DateField()
    amount_due = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )


class ParentPaymentPlanCreateSerializer(serializers.Serializer):
    invoice_id = serializers.UUIDField()
    collection_policy_id = serializers.UUIDField()
    frequency = serializers.ChoiceField(choices=ParentPaymentPlan.Frequency.choices)
    instalment_count = serializers.IntegerField(
        min_value=1,
        max_value=24,
        required=False,
    )
    instalments = CustomInstalmentSerializer(
        many=True,
        min_length=1,
        max_length=24,
        required=False,
    )


class PaymentPlanAuthorizationRequestSerializer(serializers.Serializer):
    confirmed = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=64)


class PaymentAuthorizationSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(
        source="payment_plan.invoice.invoice_number", read_only=True
    )
    payment_plan_status = serializers.CharField(
        source="payment_plan.status", read_only=True
    )
    student_name = serializers.SerializerMethodField()
    parent_name = serializers.SerializerMethodField()

    class Meta:
        model = PaymentAuthorization
        fields = (
            "id",
            "school",
            "parent",
            "parent_name",
            "wallet",
            "payment_plan",
            "payment_plan_status",
            "invoice_number",
            "student_name",
            "authorization_reference",
            "authorization_status",
            "authorized_amount",
            "currency",
            "collection_frequency",
            "authorization_date",
            "expiry_date",
            "withdrawn_at",
            "authorization_method",
            "terms_version",
            "consent_record",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_student_name(self, obj):
        student = obj.payment_plan.student
        return f"{student.first_name} {student.last_name}".strip()

    def get_parent_name(self, obj):
        return _user_display_name(obj.parent.user)


class CollectionAttemptSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(
        source="invoice.invoice_number", read_only=True
    )
    student_name = serializers.SerializerMethodField()
    parent_name = serializers.SerializerMethodField()
    instalment_number = serializers.IntegerField(
        source="instalment.instalment_number", read_only=True
    )
    wallet_payment_reference = serializers.CharField(
        source="wallet_payment.reference", read_only=True, default=None
    )

    class Meta:
        model = CollectionAttempt
        fields = (
            "id",
            "school",
            "parent",
            "parent_name",
            "student",
            "student_name",
            "invoice",
            "invoice_number",
            "wallet",
            "payment_plan",
            "instalment",
            "instalment_number",
            "wallet_payment",
            "wallet_payment_reference",
            "attempt_reference",
            "amount",
            "currency",
            "status",
            "failure_reason",
            "attempt_number",
            "scheduled_for",
            "attempted_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_student_name(self, obj):
        return f"{obj.student.first_name} {obj.student.last_name}".strip()

    def get_parent_name(self, obj):
        return _user_display_name(obj.parent.user)
