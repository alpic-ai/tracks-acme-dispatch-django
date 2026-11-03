import pytest

from acme_core import JobStatus, Priority, ValidationFailed
from acme_core.jobs import clean_job_fields, clean_priority, parse_status


class TestParseStatus:
    @pytest.mark.parametrize("value", [status.value for status in JobStatus])
    def test_every_wire_value_parses(self, value):
        assert parse_status(value) is JobStatus(value)

    @pytest.mark.parametrize("value", ["done", "IN_PROGRESS", "", None, 3])
    def test_anything_else_is_unknown(self, value):
        with pytest.raises(ValidationFailed) as caught:
            parse_status(value)
        assert caught.value.message == "unknown status"


class TestCleanPriority:
    def test_the_enum_and_its_values_parse(self):
        assert clean_priority("urgent") is Priority.URGENT
        assert clean_priority(Priority.LOW) is Priority.LOW

    @pytest.mark.parametrize("value", ["high", "", None])
    def test_anything_else_is_unknown(self, value):
        with pytest.raises(ValidationFailed, match="unknown priority"):
            clean_priority(value)


class TestCleanJobFields:
    def test_title_alone_is_enough(self):
        cleaned = clean_job_fields(title=" Furnace not igniting ")
        assert cleaned == {
            "title": "Furnace not igniting",
            "description": None,
            "priority": Priority.NORMAL,
        }

    def test_everything_at_once(self):
        cleaned = clean_job_fields(
            title="Boiler service",
            description="Annual maintenance visit",
            priority="urgent",
        )
        assert cleaned["priority"] is Priority.URGENT
        assert cleaned["description"] == "Annual maintenance visit"

    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("title", "", "title must be between 1 and 160 characters"),
            ("title", "x" * 161, "title must be between 1 and 160 characters"),
            ("description", "x" * 4001, "description must be at most 4000 characters"),
            ("priority", "asap", "unknown priority"),
        ],
    )
    def test_each_field_rule(self, field, value, message):
        data = {"title": "Boiler service"}
        data[field] = value
        with pytest.raises(ValidationFailed) as caught:
            clean_job_fields(**data)
        assert caught.value.fields == {field: message}
