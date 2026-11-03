import pytest
from django.contrib.auth import get_user_model

from acme_core import Role

pytestmark = pytest.mark.django_db

User = get_user_model()


class TestGating:
    @pytest.mark.parametrize("method", ["get", "delete"])
    def test_every_user_route_is_admin_only(self, api, dispatcher_user, method):
        assert getattr(api, method)("/api/v1/users").status_code == 403
        assert getattr(api, method)(f"/api/v1/users/{dispatcher_user.pk}").status_code == 403

    def test_admins_are_let_in(self, admin):
        assert admin.get("/api/v1/users").status_code == 200


class TestCrud:
    def test_the_payload_never_carries_a_password(self, admin, admin_user):
        body = admin.get(f"/api/v1/users/{admin_user.pk}").json()
        assert list(body) == [
            "id",
            "email",
            "name",
            "role",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def test_create_folds_the_email_and_defaults_to_dispatcher(self, admin):
        response = admin.post(
            "/api/v1/users", {"email": "New.Hire@Example.COM", "name": "Noor Haddad"}
        )
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "new.hire@example.com"
        assert body["role"] == "dispatcher"
        created = User.objects.get(pk=body["id"])
        assert not created.has_usable_password()

    def test_a_duplicate_email_is_refused_case_insensitively(self, admin, dispatcher_user):
        response = admin.post(
            "/api/v1/users", {"email": "CASEY@acme-dispatch.example", "name": "Casey Again"}
        )
        assert response.status_code == 400
        assert response.json()["error"]["fields"] == {"email": "email is already in use"}

    def test_an_unknown_role_is_refused(self, admin):
        response = admin.post(
            "/api/v1/users", {"email": "x@example.com", "name": "X", "role": "supervisor"}
        )
        assert response.json()["error"]["fields"] == {"role": "unknown role"}

    def test_role_and_is_active_filters(self, admin, admin_user, dispatcher_user):
        assert admin.get("/api/v1/users", {"role": "admin"}).json()["total"] == 1
        admin.patch(f"/api/v1/users/{dispatcher_user.pk}", {"is_active": False})
        assert admin.get("/api/v1/users", {"is_active": "false"}).json()["total"] == 1

    def test_an_unknown_role_filter_is_a_400(self, admin):
        response = admin.get("/api/v1/users", {"role": "owner"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "unknown role"

    def test_a_non_boolean_is_active_filter_is_a_400(self, admin):
        response = admin.get("/api/v1/users", {"is_active": "yes"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "is_active must be true or false"

    def test_a_password_on_create_lets_the_account_log_in(self, admin):
        response = admin.post(
            "/api/v1/users",
            {"email": "noor@example.com", "name": "Noor Haddad", "password": "quayside-9pin"},
        )
        assert response.status_code == 201
        assert "password" not in response.json()
        created = User.objects.get(email="noor@example.com")
        assert created.check_password("quayside-9pin")

    def test_a_weak_password_on_create_is_refused(self, admin):
        response = admin.post(
            "/api/v1/users",
            {"email": "noor@example.com", "name": "Noor Haddad", "password": "x"},
        )
        assert response.status_code == 400
        assert "password" in response.json()["error"]["fields"]
        assert User.objects.filter(email="noor@example.com").exists() is False

    def test_a_password_on_patch_changes_it_without_being_echoed(self, admin, dispatcher_user):
        response = admin.patch(
            f"/api/v1/users/{dispatcher_user.pk}", {"password": "clipboard-mint-9"}
        )
        assert response.status_code == 200
        assert "password" not in response.json()
        dispatcher_user.refresh_from_db()
        assert dispatcher_user.check_password("clipboard-mint-9")

    def test_a_null_password_on_patch_is_ignored_not_a_clear(self, admin, dispatcher_user):
        dispatcher_user.set_password("original-password-1")
        dispatcher_user.save()
        response = admin.patch(f"/api/v1/users/{dispatcher_user.pk}", {"password": None})
        assert response.status_code == 200
        dispatcher_user.refresh_from_db()
        assert dispatcher_user.check_password("original-password-1")


class TestGovernance:
    def test_nobody_changes_their_own_role(self, admin, admin_user):
        response = admin.patch(f"/api/v1/users/{admin_user.pk}", {"role": "dispatcher"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "you cannot change your own role"

    def test_sending_the_current_role_is_not_a_change(self, admin, admin_user):
        response = admin.patch(f"/api/v1/users/{admin_user.pk}", {"role": "admin"})
        assert response.status_code == 200

    def test_nobody_deactivates_themselves(self, admin, admin_user):
        response = admin.patch(f"/api/v1/users/{admin_user.pk}", {"is_active": False})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "you cannot deactivate yourself"

    def test_promoting_then_demoting_needs_a_second_admin(
        self, admin, admin_user, dispatcher_user
    ):
        demote = admin.patch(f"/api/v1/users/{dispatcher_user.pk}", {"role": "admin"})
        assert demote.status_code == 200
        # With two admins, the other one may now be demoted.
        response = admin.patch(f"/api/v1/users/{dispatcher_user.pk}", {"role": "dispatcher"})
        assert response.status_code == 200

    def test_a_second_admin_may_be_demoted(self, admin, admin_user, make_client):
        second = User.objects.create_user(
            "second@acme-dispatch.example", "Second Admin", role=Role.ADMIN
        )
        response = admin.patch(f"/api/v1/users/{second.pk}", {"role": "dispatcher"})
        assert response.status_code == 200
        assert response.json()["role"] == "dispatcher"

    def test_self_demotion_of_the_sole_admin_reads_as_a_role_change(self, admin, admin_user):
        # Only admins reach /users at all, so the sole admin can only be demoted
        # by themselves — and the own-role rule speaks before the last-admin one.
        response = admin.patch(f"/api/v1/users/{admin_user.pk}", {"role": "dispatcher"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "you cannot change your own role"

    def test_an_admin_may_delete_their_own_account_with_cover(self, admin_user, make_client):
        User.objects.create_user(
            "second@acme-dispatch.example", "Second Admin", role=Role.ADMIN
        )
        client = make_client(admin_user)
        assert client.delete(f"/api/v1/users/{admin_user.pk}").status_code == 204

    def test_deleting_a_dispatcher_is_fine(self, admin, dispatcher_user):
        assert admin.delete(f"/api/v1/users/{dispatcher_user.pk}").status_code == 204
        assert User.objects.filter(pk=dispatcher_user.pk).exists() is False

    def test_deleting_the_last_active_admin_is_refused(
        self, admin, admin_user, dispatcher_user
    ):
        response = admin.delete(f"/api/v1/users/{admin_user.pk}")
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "cannot remove the last active admin"

    def test_an_inactive_admin_does_not_count_as_cover(self, admin, admin_user):
        User.objects.create_user(
            "inactive@acme-dispatch.example", "Gone Admin", role=Role.ADMIN, is_active=False
        )
        response = admin.delete(f"/api/v1/users/{admin_user.pk}")
        assert response.status_code == 400
