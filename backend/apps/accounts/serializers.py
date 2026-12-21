from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework import serializers

from apps.accounts.models import (
    ParentRegistrationInvitation,
    SchoolMembership,
    StaffInvitation,
)
from apps.core.serializers import ReadOnlyModelSerializer

User = get_user_model()


class MembershipSummarySerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)

    class Meta:
        model = SchoolMembership
        fields = ["id", "school", "school_name", "role", "is_active"]


class MembershipAdminSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_first_name = serializers.CharField(source="user.first_name", read_only=True)
    user_last_name = serializers.CharField(source="user.last_name", read_only=True)

    class Meta:
        model = SchoolMembership
        fields = [
            "id",
            "user",
            "user_email",
            "user_first_name",
            "user_last_name",
            "school",
            "role",
            "is_active",
            "created_at",
        ]


class SchoolMembershipSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = SchoolMembership
        fields = ["id", "school", "user", "role", "is_active", "created_at"]


class UserProfileSerializer(serializers.ModelSerializer):
    memberships = MembershipSummarySerializer(
        source="school_memberships",
        many=True,
        read_only=True,
    )
    active_school = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "profile_photo",
            "email_verified",
            "is_active",
            "is_superuser",
            "memberships",
            "active_school",
            "roles",
            "permissions",
        ]
        read_only_fields = [
            "id",
            "email",
            "email_verified",
            "is_active",
            "is_superuser",
            "memberships",
            "active_school",
            "roles",
            "permissions",
        ]

    def validate(self, attrs):
        protected = {
            "email",
            "email_verified",
            "email_verified_at",
            "is_active",
            "is_superuser",
            "memberships",
            "active_school",
            "roles",
            "permissions",
            "school_memberships",
            "groups",
            "user_permissions",
        }
        attempted = protected.intersection(self.initial_data)
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be changed through your profile."
                    for field in attempted
                }
            )
        return attrs

    def get_active_school(self, obj):
        request = self.context.get("request")
        school = getattr(request, "active_school", None) if request else None
        if school is None:
            return None
        return {"id": str(school.pk), "name": school.name}

    def get_roles(self, obj):
        request = self.context.get("request")
        school = getattr(request, "active_school", None) if request else None
        if school is None:
            return []
        return list(
            obj.school_memberships.filter(school=school, is_active=True)
            .order_by("role")
            .values_list("role", flat=True)
        )

    def get_permissions(self, obj):
        request = self.context.get("request")
        school = getattr(request, "active_school", None) if request else None
        if obj.is_superuser:
            return ["platform.manage", "schools.manage", "users.manage"]
        if school is None:
            return []
        roles = set(
            obj.school_memberships.filter(school=school, is_active=True).values_list(
                "role", flat=True
            )
        )
        permissions = set()
        if roles & {"SUPER_ADMIN", "SCHOOL_ADMIN"}:
            permissions.update(
                {
                    "school.manage",
                    "users.manage",
                    "students.manage",
                    "parents.manage",
                    "academics.manage",
                    "fees.manage",
                    "invoices.manage",
                    "reports.view",
                }
            )
        if roles & {"SUPER_ADMIN", "SCHOOL_ACCOUNTANT"}:
            permissions.update(
                {
                    "finance.view",
                    "fees.manage",
                    "invoices.manage",
                    "payments.review",
                    "reports.view",
                }
            )
        if "TEACHER" in roles:
            permissions.update({"classes.view_assigned", "students.view_assigned"})
        if "PARENT" in roles:
            permissions.update(
                {"profile.manage", "students.view_linked", "invoices.view"}
            )
        return sorted(permissions)


class ParentRegistrationSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=30)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    reference = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        normalized = User.objects.normalize_email(value).casefold()
        try:
            validate_email(normalized)
        except DjangoValidationError as exc:
            raise serializers.ValidationError("Enter a valid email address.") from exc
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )
        return normalized

    def validate_phone_number(self, value):
        digits = "".join(character for character in value if character.isdigit())
        if not 7 <= len(digits) <= 15:
            raise serializers.ValidationError("Enter a valid phone number.")
        if any(character not in "+0123456789 ()-" for character in value):
            raise serializers.ValidationError("Enter a valid phone number.")
        return value.strip()

    def validate(self, attrs):
        if {"role", "is_staff", "is_superuser", "permissions"}.intersection(
            self.initial_data
        ):
            raise serializers.ValidationError(
                {"role": "Public parent registration cannot assign staff roles."}
            )
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        password_user = User(
            email=attrs["email"],
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
        )
        try:
            password_validation.validate_password(attrs["password"], password_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return User.objects.normalize_email(value).casefold()


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return User.objects.normalize_email(value).casefold()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(trim_whitespace=False)


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        user = self.context["request"].user
        try:
            password_validation.validate_password(attrs["new_password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {"new_password": list(exc.messages)}
            ) from exc
        return attrs


class StaffInvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=StaffInvitation.Role.choices)


class ParentInvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    student_id = serializers.UUIDField()
    relationship_type = serializers.ChoiceField(
        choices=ParentRegistrationInvitation.RelationshipType.choices,
        default=ParentRegistrationInvitation.RelationshipType.GUARDIAN,
    )


class ActiveSchoolSerializer(serializers.Serializer):
    school_id = serializers.UUIDField()


class StaffInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField(trim_whitespace=False)
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    phone_number = serializers.CharField(
        max_length=30, required=False, allow_blank=True
    )
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        required=False,
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        required=False,
    )

    def validate(self, attrs):
        has_password = "password" in attrs or "password_confirm" in attrs
        if has_password:
            required = ("first_name", "last_name", "password", "password_confirm")
            if any(field not in attrs for field in required):
                raise serializers.ValidationError(
                    {"detail": "Provide the name and matching password fields."}
                )
            if attrs["password"] != attrs["password_confirm"]:
                raise serializers.ValidationError(
                    {"password_confirm": "Passwords do not match."}
                )
            try:
                password_validation.validate_password(
                    attrs["password"],
                    User(
                        email="",
                        first_name=attrs["first_name"],
                        last_name=attrs["last_name"],
                    ),
                )
            except DjangoValidationError as exc:
                raise serializers.ValidationError(
                    {"password": list(exc.messages)}
                ) from exc
        return attrs
