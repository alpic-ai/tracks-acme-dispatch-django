import pytest
from django.contrib.auth import get_user_model

from accounts.models import ApiToken

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return get_user_model().objects.create_user("ops@example.com", "Rosa Diaz")


def test_issue_returns_the_plaintext_exactly_once(user):
    token, plaintext = ApiToken.objects.issue(user, "integration")
    assert plaintext not in (token.token_hash, token.name)
    assert token.token_hash == ApiToken.digest(plaintext)
    assert len(plaintext) == 40


def test_only_the_digest_is_stored(user):
    _, plaintext = ApiToken.objects.issue(user, "integration")
    stored = ApiToken.objects.get(user=user)
    assert stored.token_hash != plaintext
    assert ApiToken.objects.filter(token_hash=ApiToken.digest(plaintext)).exists()


def test_a_fresh_token_has_never_been_used(user):
    token, _ = ApiToken.objects.issue(user, "integration")
    assert token.last_used_at is None


def test_two_issues_do_not_collide(user):
    _, first = ApiToken.objects.issue(user, "reporting")
    _, second = ApiToken.objects.issue(user, "reporting")
    assert first != second
