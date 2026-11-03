import pytest

from acme_core import ValidationFailed
from acme_core.technicians import check_assignable, clean_skill_tags, clean_technician


class TestSkillTags:
    def test_tags_are_lowered_deduplicated_and_sorted(self):
        assert clean_skill_tags(["HVAC", " plumbing ", "hvac", "Electrical"]) == [
            "electrical",
            "hvac",
            "plumbing",
        ]

    def test_an_empty_list_is_allowed(self):
        assert clean_skill_tags([]) == []

    @pytest.mark.parametrize("value", [None, "hvac", [1, 2], ["hvac", None], {"hvac"}])
    def test_anything_but_a_list_of_strings_is_refused(self, value):
        with pytest.raises(ValidationFailed) as caught:
            clean_skill_tags(value)
        assert caught.value.message == "skill tags must be an array of strings"

    @pytest.mark.parametrize("tag", ["", "   ", "x" * 41])
    def test_each_tag_has_bounds(self, tag):
        with pytest.raises(ValidationFailed) as caught:
            clean_skill_tags(["hvac", tag])
        assert caught.value.message == "each skill tag must be between 1 and 40 characters"

    def test_duplicates_created_by_folding_collapse(self):
        assert clean_skill_tags(["Gas Fitting", "gas fitting "]) == ["gas fitting"]


class TestCleanTechnician:
    def test_a_complete_technician(self):
        cleaned = clean_technician(
            name=" Dana Reyes ",
            phone="555-0102",
            skill_tags=["HVAC"],
            hourly_cost_cents=8000,
        )
        assert cleaned == {
            "name": "Dana Reyes",
            "phone": "555-0102",
            "skill_tags": ["hvac"],
            "hourly_cost_cents": 8000,
            "is_active": True,
        }

    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("name", "", "name must be between 1 and 120 characters"),
            ("phone", "1" * 33, "phone must be between 7 and 32 characters"),
            ("skill_tags", "hvac", "skill tags must be an array of strings"),
            ("hourly_cost_cents", 0, "hourly cost must be greater than zero"),
            ("hourly_cost_cents", "80", "hourly cost must be an integer"),
            ("is_active", "yes", "is active must be true or false"),
        ],
    )
    def test_each_field_rule(self, field, value, message):
        data = {
            "name": "Dana Reyes",
            "phone": None,
            "skill_tags": [],
            "hourly_cost_cents": 8000,
            "is_active": True,
        }
        data[field] = value
        with pytest.raises(ValidationFailed) as caught:
            clean_technician(**data)
        assert caught.value.fields == {field: message}


def test_an_inactive_technician_cannot_take_new_work():
    with pytest.raises(ValidationFailed) as caught:
        check_assignable(False)
    assert caught.value.message == "technician is not active"
    check_assignable(True)
