import pytest

from acme_core import ValidationFailed
from records.models import Technician
from records.services.technicians import (
    create_technician,
    delete_technician,
    update_technician,
)

pytestmark = pytest.mark.django_db


def make(**overrides):
    payload = {"name": "Dana Reyes", "hourly_cost_cents": 8000, "skill_tags": ["HVAC"]}
    payload.update(overrides)
    return create_technician(payload)


def test_create_normalizes_the_tags():
    technician = make(skill_tags=["HVAC", " plumbing", "hvac"])
    technician.refresh_from_db()
    assert technician.skill_tags == ["hvac", "plumbing"]
    assert technician.is_active is True


def test_tags_default_to_an_empty_list():
    technician = make(skill_tags=[])
    del technician
    bare = create_technician({"name": "Lee Fontaine", "hourly_cost_cents": 7000})
    assert bare.skill_tags == []


def test_create_refuses_a_free_rate():
    with pytest.raises(ValidationFailed, match="hourly cost must be greater than zero"):
        make(hourly_cost_cents=0)
    assert Technician.objects.count() == 0


def test_update_merges_and_recleans():
    technician = make()
    update_technician(technician, {"skill_tags": ["Boilers", "HVAC"]})
    technician.refresh_from_db()
    assert technician.skill_tags == ["boilers", "hvac"]
    assert technician.hourly_cost_cents == 8000


def test_a_technician_can_be_benched():
    technician = make()
    update_technician(technician, {"is_active": False})
    technician.refresh_from_db()
    assert technician.is_active is False


def test_delete_removes_the_row():
    technician = make()
    delete_technician(technician)
    assert Technician.objects.count() == 0
