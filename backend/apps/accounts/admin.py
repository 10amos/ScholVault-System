from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import AuthEvent, SchoolMembership, User
from apps.core.admin import TenantScopedAdmin


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active")
    list_filter = ("is_staff", "is_superuser", "is_active")
    search_fields = ("email", "first_name", "last_name")
    readonly_fields = (
        "id",
        "date_joined",
        "created_at",
        "updated_at",
        "email_verified",
        "email_verified_at",
    )
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Personal information",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "phone_number",
                    "profile_photo",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
        ("Record timestamps", {"fields": ("id", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "is_active", "is_staff"),
            },
        ),
    )

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(
            school_memberships__school__memberships__user=request.user,
            school_memberships__school__memberships__is_active=True,
        ).distinct()

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            fields.extend(
                [
                    "email",
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ]
            )
        return fields

    def save_model(self, request, obj, form, change):
        old_is_active = None
        if change:
            old_is_active = User.objects.values_list("is_active", flat=True).get(
                pk=obj.pk
            )
        super().save_model(request, obj, form, change)
        if old_is_active is not None and old_is_active != obj.is_active:
            AuthEvent.objects.create(
                user=obj,
                action=(
                    AuthEvent.Action.ACCOUNT_REACTIVATED
                    if obj.is_active
                    else AuthEvent.Action.ACCOUNT_SUSPENDED
                ),
                ip_address=request.META.get("REMOTE_ADDR") or None,
                user_agent=request.META.get("HTTP_USER_AGENT", "")[:512],
            )


@admin.register(SchoolMembership)
class SchoolMembershipAdmin(TenantScopedAdmin):
    list_display = ("user", "school", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "school")
    search_fields = (
        "user__email",
        "user__first_name",
        "user__last_name",
        "school__name",
    )
    autocomplete_fields = ("user", "school")

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "role" and not request.user.is_superuser:
            blocked = {
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            }
            kwargs["choices"] = [
                choice for choice in db_field.choices if choice[0] not in blocked
            ]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser and obj.role in {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("You cannot assign administrative roles.")
        if not request.user.is_superuser and obj.user_id == request.user.pk:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("You cannot change your own school memberships.")
        old_membership = None
        if change:
            old_membership = SchoolMembership.objects.get(pk=obj.pk)
        super().save_model(request, obj, form, change)
        if old_membership is None:
            action = AuthEvent.Action.MEMBERSHIP_CREATED
        elif old_membership.is_active and not obj.is_active:
            action = AuthEvent.Action.MEMBERSHIP_REVOKED
        elif (
            old_membership.role != obj.role
            or not old_membership.is_active
            and obj.is_active
        ):
            action = AuthEvent.Action.ROLE_ASSIGNED
        else:
            return
        AuthEvent.objects.create(
            user=request.user,
            school=obj.school,
            action=action,
            ip_address=request.META.get("REMOTE_ADDR") or None,
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:512],
        )


@admin.register(AuthEvent)
class AuthEventAdmin(admin.ModelAdmin):
    list_display = ("action", "user", "school", "ip_address", "created_at")
    list_filter = ("action", "school", "created_at")
    readonly_fields = tuple(field.name for field in AuthEvent._meta.fields)
    ordering = ("-created_at",)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if not request.user.is_superuser:
            return queryset.none()
        return queryset.select_related("user", "school")

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
