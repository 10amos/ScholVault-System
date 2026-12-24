import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.academics.models import Class
from apps.accounts.auth_services import token_digest
from apps.accounts.models import (
    AuthEvent,
    ParentRegistrationInvitation,
    SchoolMembership,
    StaffInvitation,
    User,
)
from apps.accounts.services import assign_school_role
from apps.parents.models import ParentStudentRelationship
from apps.parents.services import link_parent_to_student, register_parent
from apps.schools.services import create_school
from apps.students.models import Student


class HealthCheckTests(TestCase):
    def test_health_endpoint_returns_service_status(self):
        response = APIClient().get("/api/v1/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "healthy", "service": "ScholVault API"},
        )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    REST_FRAMEWORK={
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            "auth_login": "100/min",
            "auth_register": "100/hour",
            "auth_password_reset": "100/hour",
            "auth_email": "100/hour",
            "auth_invitation": "100/hour",
        },
    },
)
class AuthenticationAPITests(TestCase):
    parent_password = "Parent-Blue-Whale-Compass-2026!"
    staff_password = "Staff-Copper-Mountain-Bridge-2026!"

    def setUp(self):
        self.school = create_school(name="North School", school_code="AUTH-NORTH")
        self.admin = User.objects.create_user(
            email="admin@auth.test",
            password=self.staff_password,
            email_verified=True,
            email_verified_at=timezone.now(),
        )
        assign_school_role(
            user=self.admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.student = self.make_student(self.school, "N-001", "Ada")
        self.parent_reference = "parent-reference-secret"
        self.parent_invitation = ParentRegistrationInvitation.objects.create(
            school=self.school,
            email="parent@auth.test",
            token_digest=token_digest(self.parent_reference),
            student=self.student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
            expires_at=timezone.now() + timedelta(days=1),
            invited_by=self.admin,
        )
        self.client = APIClient()
        self.request_number = 1
        self.ip_segment = secrets.randbelow(254) + 1
        mail.outbox.clear()

    def make_student(self, school, admission_number, first_name):
        return Student.objects.create(
            school=school,
            admission_number=admission_number,
            first_name=first_name,
            last_name="Example",
            date_of_birth="2018-05-10",
        )

    def post(self, path, data, *, client=None):
        self.request_number += 1
        return (client or self.client).post(
            path,
            data,
            format="json",
            REMOTE_ADDR=f"198.18.{self.ip_segment}.{self.request_number}",
        )

    def create_verified_user(self, email="verified@auth.test"):
        user = User.objects.create_user(
            email=email,
            password=self.staff_password,
            email_verified=True,
            email_verified_at=timezone.now(),
        )
        assign_school_role(
            user=user,
            school=self.school,
            role=SchoolMembership.Role.PARENT,
        )
        return user

    def parent_registration_payload(self, **overrides):
        return {
            "first_name": "Pat",
            "last_name": "Example",
            "email": "parent@auth.test",
            "phone_number": "+2348012345678",
            "password": self.parent_password,
            "password_confirm": self.parent_password,
            "reference": self.parent_reference,
            **overrides,
        }

    def test_parent_registration_consumes_school_reference_and_sends_verification(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(
                "/api/v1/auth/register/parent/",
                self.parent_registration_payload(),
            )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="parent@auth.test")
        self.assertTrue(user.check_password(self.parent_password))
        self.assertFalse(user.email_verified)
        self.assertTrue(
            SchoolMembership.objects.filter(
                user=user,
                school=self.school,
                role=SchoolMembership.Role.PARENT,
                is_active=True,
            ).exists()
        )
        self.assertTrue(
            user.parent_profiles.get(school=self.school)
            .student_relationships.filter(student=self.student)
            .exists()
        )
        self.parent_invitation.refresh_from_db()
        self.assertEqual(
            self.parent_invitation.status,
            ParentRegistrationInvitation.Status.ACCEPTED,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/verify-email?token=", mail.outbox[0].body)
        self.assertNotIn("password", response.json())

    def test_parent_registration_rejects_duplicate_weak_and_role_escalation(self):
        User.objects.create_user(
            email="existing@auth.test", password=self.staff_password
        )
        duplicate = self.post(
            "/api/v1/auth/register/parent/",
            self.parent_registration_payload(email="EXISTING@auth.test"),
        )
        weak_password = self.post(
            "/api/v1/auth/register/parent/",
            self.parent_registration_payload(
                email="weak@auth.test",
                password="password",
                password_confirm="password",
            ),
        )
        role_escalation = self.post(
            "/api/v1/auth/register/parent/",
            self.parent_registration_payload(
                email="role@auth.test",
                role="SCHOOL_ADMIN",
            ),
        )

        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(weak_password.status_code, 400)
        self.assertEqual(role_escalation.status_code, 400)
        self.assertFalse(User.objects.filter(email="role@auth.test").exists())

    def test_parent_registration_rejects_invalid_reference_and_email(self):
        invalid_reference = self.post(
            "/api/v1/auth/register/parent/",
            self.parent_registration_payload(
                email="wrong-reference@auth.test",
                reference="not-the-school-reference",
            ),
        )
        invalid_email = self.post(
            "/api/v1/auth/register/parent/",
            self.parent_registration_payload(email="not-an-email"),
        )

        self.assertEqual(invalid_reference.status_code, 400)
        self.assertEqual(invalid_email.status_code, 400)
        self.assertFalse(
            User.objects.filter(email="wrong-reference@auth.test").exists()
        )

    def test_parent_invitation_resend_rotates_token_and_preserves_student_link(self):
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(
                "/api/v1/parents/invitations/resend/",
                {"email": "PARENT@auth.test"},
                client=admin_client,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "parent@auth.test")
        self.parent_invitation.refresh_from_db()
        self.assertEqual(
            self.parent_invitation.status,
            ParentRegistrationInvitation.Status.CANCELED,
        )
        resent_invitation = ParentRegistrationInvitation.objects.get(
            school=self.school,
            email="parent@auth.test",
            status=ParentRegistrationInvitation.Status.PENDING,
        )
        self.assertEqual(resent_invitation.student, self.student)
        self.assertEqual(
            resent_invitation.relationship_type,
            ParentStudentRelationship.RelationshipType.GUARDIAN,
        )
        self.assertNotEqual(
            resent_invitation.token_digest,
            self.parent_invitation.token_digest,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("parent@auth.test", mail.outbox[0].to)
        raw_token = re.search(
            r"register\?reference=([^\s]+)",
            mail.outbox[0].body,
        ).group(1)
        self.assertEqual(resent_invitation.token_digest, token_digest(raw_token))

    def test_parent_invitation_resend_renews_expired_invitation(self):
        self.parent_invitation.expires_at = timezone.now() - timedelta(minutes=1)
        self.parent_invitation.save(update_fields=["expires_at"])
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(
                "/api/v1/parents/invitations/resend/",
                {"email": "parent@auth.test"},
                client=admin_client,
            )

        self.assertEqual(response.status_code, 200)
        self.parent_invitation.refresh_from_db()
        self.assertEqual(
            self.parent_invitation.status,
            ParentRegistrationInvitation.Status.EXPIRED,
        )
        self.assertTrue(
            ParentRegistrationInvitation.objects.filter(
                school=self.school,
                email="parent@auth.test",
                status=ParentRegistrationInvitation.Status.PENDING,
                expires_at__gt=timezone.now(),
            ).exists()
        )

    def test_parent_invitation_resend_rejects_when_no_pending_invitation(self):
        self.parent_invitation.status = ParentRegistrationInvitation.Status.CANCELED
        self.parent_invitation.save(update_fields=["status"])
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)

        response = self.post(
            "/api/v1/parents/invitations/resend/",
            {"email": "parent@auth.test"},
            client=admin_client,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_staff_invitation_acceptance_is_role_bound_and_single_use(self):
        inviter = APIClient()
        inviter.force_authenticate(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            invite_response = self.post(
                "/api/v1/auth/invitations/staff/",
                {"email": "teacher@auth.test", "role": "TEACHER"},
                client=inviter,
            )
        self.assertEqual(invite_response.status_code, 201)
        self.assertNotIn("token", invite_response.json())
        raw_token = re.search(
            r"accept-invitation\?token=([^\s]+)",
            mail.outbox[-1].body,
        ).group(1)

        accept_response = self.post(
            "/api/v1/auth/invitations/accept/",
            {
                "token": raw_token,
                "first_name": "Taylor",
                "last_name": "Teacher",
                "password": self.staff_password,
                "password_confirm": self.staff_password,
            },
            client=APIClient(),
        )
        self.assertEqual(accept_response.status_code, 200)
        teacher = User.objects.get(email="teacher@auth.test")
        self.assertTrue(teacher.email_verified)
        self.assertTrue(
            teacher.school_memberships.filter(
                school=self.school,
                role=SchoolMembership.Role.TEACHER,
                is_active=True,
            ).exists()
        )
        self.assertIn(settings.JWT_ACCESS_COOKIE_NAME, accept_response.cookies)
        reuse_response = self.post(
            "/api/v1/auth/invitations/accept/",
            {
                "token": raw_token,
                "first_name": "Taylor",
                "last_name": "Teacher",
                "password": self.staff_password,
                "password_confirm": self.staff_password,
            },
            client=APIClient(),
        )
        self.assertEqual(reuse_response.status_code, 400)

    @override_settings(JWT_COOKIE_SECURE=True)
    def test_login_issues_http_only_secure_cookies_without_token_body(self):
        self.create_verified_user()
        response = self.post(
            "/api/v1/auth/login/",
            {"email": "verified@auth.test", "password": self.staff_password},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("access", response.json())
        self.assertNotIn("refresh", response.json())
        access_cookie = response.cookies[settings.JWT_ACCESS_COOKIE_NAME]
        refresh_cookie = response.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(access_cookie["httponly"])
        self.assertTrue(refresh_cookie["httponly"])
        self.assertTrue(access_cookie["secure"])
        self.assertEqual(refresh_cookie["path"], "/api/v1/auth/")
        self.assertEqual(
            response.json()["memberships"][0]["role"],
            SchoolMembership.Role.PARENT,
        )

    def test_login_is_csrf_protected_and_refresh_tokens_rotate(self):
        self.create_verified_user()
        client = APIClient(enforce_csrf_checks=True)
        csrf_response = client.get("/api/v1/auth/csrf/")
        csrf_token = csrf_response.json()["csrfToken"]
        missing_csrf = self.post(
            "/api/v1/auth/login/",
            {"email": "verified@auth.test", "password": self.staff_password},
            client=client,
        )
        self.assertEqual(missing_csrf.status_code, 403)

        login = client.post(
            "/api/v1/auth/login/",
            {"email": "verified@auth.test", "password": self.staff_password},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login.status_code, 200)
        old_refresh = login.cookies[settings.JWT_REFRESH_COOKIE_NAME].value
        rotated = client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(rotated.status_code, 200)
        new_refresh = rotated.cookies[settings.JWT_REFRESH_COOKIE_NAME].value
        self.assertNotEqual(old_refresh, new_refresh)

        client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = old_refresh
        reused = client.post(
            "/api/v1/auth/refresh/",
            {},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(reused.status_code, 401)

    def test_unverified_and_invalid_credentials_do_not_authenticate(self):
        User.objects.create_user(
            email="unverified@auth.test",
            password=self.staff_password,
        )
        unverified = self.post(
            "/api/v1/auth/login/",
            {"email": "unverified@auth.test", "password": self.staff_password},
        )
        wrong_password = self.post(
            "/api/v1/auth/login/",
            {"email": "admin@auth.test", "password": "incorrect"},
        )
        unknown_user = self.post(
            "/api/v1/auth/login/",
            {"email": "unknown@auth.test", "password": "incorrect"},
        )

        self.assertEqual(unverified.status_code, 401)
        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(unknown_user.status_code, 401)
        self.assertEqual(wrong_password.json(), unknown_user.json())

    def test_parent_data_and_active_school_are_limited_to_memberships(self):
        parent_user = User.objects.create_user(
            email="parent-scope@auth.test",
            password=self.parent_password,
        )
        parent = register_parent(user=parent_user, school=self.school)
        link_parent_to_student(
            parent=parent,
            student=self.student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
        )
        other_school = create_school(name="South School", school_code="AUTH-SOUTH")
        other_student = self.make_student(other_school, "S-001", "Sam")
        other_parent_user = User.objects.create_user(
            email="other-parent@auth.test",
            password=self.parent_password,
        )
        other_parent = register_parent(user=other_parent_user, school=other_school)
        link_parent_to_student(
            parent=other_parent,
            student=other_student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
        )

        client = APIClient()
        client.force_authenticate(parent_user)
        students = client.get("/api/v1/students/")
        cross_school = client.get(f"/api/v1/students/{other_student.pk}/")
        switch = self.post(
            "/api/v1/auth/me/active-school/",
            {"school_id": str(other_school.pk)},
            client=client,
        )
        profile_escalation = client.patch(
            "/api/v1/auth/me/",
            {"roles": ["SCHOOL_ADMIN"]},
            format="json",
            client=client,
        )

        self.assertEqual(students.status_code, 200)
        self.assertEqual([item["id"] for item in students.data], [str(self.student.pk)])
        self.assertEqual(cross_school.status_code, 404)
        self.assertEqual(switch.status_code, 403)
        self.assertEqual(profile_escalation.status_code, 400)
        self.assertFalse(
            SchoolMembership.objects.filter(
                user=parent_user,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
                is_active=True,
            ).exists()
        )

    def test_membership_revocation_is_school_scoped_and_audited(self):
        accountant = User.objects.create_user(
            email="accountant@auth.test",
            password=self.staff_password,
        )
        membership = assign_school_role(
            user=accountant,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ACCOUNTANT,
            actor=self.admin,
        )
        client = APIClient()
        client.force_authenticate(self.admin)

        self_revoke = self.post(
            f"/api/v1/auth/memberships/"
            f"{self.admin.school_memberships.get(school=self.school).pk}/revoke/",
            {},
            client=client,
        )
        revoke = self.post(
            f"/api/v1/auth/memberships/{membership.pk}/revoke/",
            {},
            client=client,
        )

        self.assertEqual(self_revoke.status_code, 403)
        self.assertEqual(revoke.status_code, 200)
        membership.refresh_from_db()
        self.assertFalse(membership.is_active)
        self.assertTrue(
            AuthEvent.objects.filter(
                user=self.admin,
                school=self.school,
                action=AuthEvent.Action.MEMBERSHIP_REVOKED,
            ).exists()
        )

    def test_teacher_assignment_limits_class_api(self):
        assigned_class = Class.objects.create(
            school=self.school,
            name="Grade One",
            level=1,
        )
        unassigned_class = Class.objects.create(
            school=self.school,
            name="Grade Two",
            level=2,
        )
        teacher = User.objects.create_user(
            email="teacher@auth.test",
            password=self.staff_password,
        )
        assign_school_role(
            user=teacher,
            school=self.school,
            role=SchoolMembership.Role.TEACHER,
        )
        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)

        assigned = self.post(
            "/api/v1/academics/teacher-assignments/assign/",
            {
                "class_id": str(assigned_class.pk),
                "teacher_id": str(teacher.pk),
            },
            client=admin_client,
        )
        teacher_client = APIClient()
        teacher_client.force_authenticate(teacher)
        visible_classes = teacher_client.get("/api/v1/academics/classes/")

        self.assertEqual(assigned.status_code, 201)
        self.assertEqual(visible_classes.status_code, 200)
        self.assertEqual(
            [item["id"] for item in visible_classes.data],
            [str(assigned_class.pk)],
        )
        self.assertNotIn(
            str(unassigned_class.pk),
            [item["id"] for item in visible_classes.data],
        )

    def test_expired_staff_invitation_cannot_be_accepted(self):
        raw_token = "expired-staff-invitation"
        invitation = StaffInvitation.objects.create(
            school=self.school,
            email="expired-teacher@auth.test",
            token_digest=token_digest(raw_token),
            intended_role=SchoolMembership.Role.TEACHER,
            expires_at=timezone.now() - timedelta(seconds=1),
            invited_by=self.admin,
        )

        response = self.post(
            "/api/v1/auth/invitations/accept/",
            {
                "token": raw_token,
                "first_name": "Expired",
                "last_name": "Teacher",
                "password": self.staff_password,
                "password_confirm": self.staff_password,
            },
        )

        self.assertEqual(response.status_code, 400)
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, StaffInvitation.Status.EXPIRED)
        self.assertFalse(User.objects.filter(email=invitation.email).exists())

    def test_platform_superuser_can_suspend_accounts_and_schools(self):
        target = self.create_verified_user(email="suspend@auth.test")
        platform_admin = User.objects.create_superuser(
            email="platform@auth.test",
            password=self.staff_password,
        )
        client = APIClient()
        client.force_authenticate(platform_admin)

        account_response = self.post(
            f"/api/v1/auth/users/{target.pk}/suspend/",
            {},
            client=client,
        )
        school_response = self.post(
            f"/api/v1/auth/schools/{self.school.pk}/suspend/",
            {},
            client=client,
        )

        self.assertEqual(account_response.status_code, 200)
        self.assertEqual(school_response.status_code, 200)
        target.refresh_from_db()
        self.school.refresh_from_db()
        self.assertFalse(target.is_active)
        self.assertEqual(self.school.status, self.school.Status.SUSPENDED)
        self.assertTrue(
            AuthEvent.objects.filter(
                user=target,
                action=AuthEvent.Action.ACCOUNT_SUSPENDED,
            ).exists()
        )
        self.assertTrue(
            AuthEvent.objects.filter(
                user=platform_admin,
                school=self.school,
                action=AuthEvent.Action.SCHOOL_SUSPENDED,
            ).exists()
        )

    def test_password_reset_and_change_invalidate_refresh_sessions(self):
        user = self.create_verified_user(email="reset@auth.test")
        login = self.post(
            "/api/v1/auth/login/",
            {"email": user.email, "password": self.staff_password},
        )
        old_refresh = login.cookies[settings.JWT_REFRESH_COOKIE_NAME].value
        request_reset = self.post(
            "/api/v1/auth/password/reset/",
            {"email": user.email},
        )
        self.assertEqual(request_reset.status_code, 200)
        link = re.search(
            r"reset-password\?uid=([^&\s]+)&token=([^\s]+)",
            mail.outbox[-1].body,
        )
        self.assertIsNotNone(link)
        reset = self.post(
            "/api/v1/auth/password/reset/confirm/",
            {
                "uid": link.group(1),
                "token": link.group(2),
                "new_password": "Reset-Teal-River-Anchor-2027!",
                "password_confirm": "Reset-Teal-River-Anchor-2027!",
            },
        )
        self.assertEqual(reset.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Reset-Teal-River-Anchor-2027!"))
        self.assertTrue(
            AuthEvent.objects.filter(
                user=user,
                action=AuthEvent.Action.PASSWORD_RESET,
            ).exists()
        )

        client = APIClient()
        client.cookies[settings.JWT_REFRESH_COOKIE_NAME] = old_refresh
        old_session = self.post("/api/v1/auth/refresh/", {}, client=client)
        self.assertEqual(old_session.status_code, 401)

        new_login = self.post(
            "/api/v1/auth/login/",
            {"email": user.email, "password": "Reset-Teal-River-Anchor-2027!"},
        )
        change = self.post(
            "/api/v1/auth/password/change/",
            {
                "current_password": "Reset-Teal-River-Anchor-2027!",
                "new_password": "Changed-Orange-Prairie-Path-2028!",
                "password_confirm": "Changed-Orange-Prairie-Path-2028!",
            },
            client=self.client,
        )
        self.assertEqual(new_login.status_code, 200)
        self.assertEqual(change.status_code, 200)
        self.assertEqual(
            change.cookies[settings.JWT_REFRESH_COOKIE_NAME]["max-age"],
            0,
        )
