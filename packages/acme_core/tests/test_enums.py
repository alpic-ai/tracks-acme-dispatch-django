import pytest

from acme_core import JobStatus, Priority, Role


@pytest.mark.parametrize(
    ("enum", "values"),
    [
        (Role, ["admin", "dispatcher"]),
        (Priority, ["low", "normal", "urgent"]),
        (
            JobStatus,
            [
                "requested",
                "scheduled",
                "in_progress",
                "completed",
                "invoiced",
                "cancelled",
            ],
        ),
    ],
)
def test_wire_values(enum, values):
    assert [member.value for member in enum] == values


def test_members_interpolate_as_their_wire_value():
    assert f"{JobStatus.IN_PROGRESS}" == "in_progress"
    assert f"{Priority.URGENT}" == "urgent"


def test_parses_from_the_wire_value():
    assert JobStatus("cancelled") is JobStatus.CANCELLED
    with pytest.raises(ValueError, match="archived"):
        JobStatus("archived")
