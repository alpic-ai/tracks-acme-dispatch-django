import pytest

from acme_core import ValidationFailed
from acme_core.validation import (
    FieldErrors,
    clean_bool,
    clean_email,
    clean_phone,
    clean_positive_int,
    clean_text,
)


class TestCleanText:
    def test_trims_surrounding_whitespace(self):
        assert clean_text("  Rosa Diaz \n", label="name", max_length=120) == "Rosa Diaz"

    def test_length_is_judged_after_trimming(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_text("   ", label="name", max_length=120)
        assert caught.value.message == "name must be between 1 and 120 characters"

    @pytest.mark.parametrize("value", [None, 7, ["x"], {"name": "x"}, True])
    def test_only_a_string_will_do(self, value):
        with pytest.raises(ValidationFailed, match="name must be a string"):
            clean_text(value, label="name", max_length=120)

    def test_too_long_is_refused(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_text("x" * 121, label="name", max_length=120)
        assert caught.value.message == "name must be between 1 and 120 characters"

    def test_the_maximum_itself_is_allowed(self):
        assert clean_text("x" * 120, label="name", max_length=120) == "x" * 120

    def test_optional_none_stays_none(self):
        assert clean_text(None, label="notes", max_length=2000, required=False) is None

    def test_optional_blank_collapses_to_none(self):
        assert clean_text("   ", label="notes", max_length=2000, required=False) is None

    def test_optional_over_length_message_has_no_lower_bound(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_text("x" * 2001, label="notes", max_length=2000, required=False)
        assert caught.value.message == "notes must be at most 2000 characters"

    def test_optional_non_string_is_still_a_type_error(self):
        with pytest.raises(ValidationFailed, match="notes must be a string"):
            clean_text(9, label="notes", max_length=2000, required=False)


class TestCleanEmail:
    def test_a_plain_address_passes(self):
        assert clean_email("ops@example.com") == "ops@example.com"

    def test_the_at_sign_is_the_whole_test(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_email("ops.example.com")
        assert caught.value.message == "email must contain @"

    def test_optional_email_may_be_absent(self):
        assert clean_email(None, label="contact email", required=False) is None

    def test_the_label_names_the_field(self):
        with pytest.raises(ValidationFailed, match="contact email must contain @"):
            clean_email("nobody", label="contact email", required=False)


class TestCleanPhone:
    def test_within_bounds(self):
        assert clean_phone("555-0100") == "555-0100"

    @pytest.mark.parametrize("value", ["555", "x" * 33])
    def test_out_of_bounds(self, value):
        with pytest.raises(ValidationFailed) as caught:
            clean_phone(value)
        assert caught.value.message == "phone must be between 7 and 32 characters"

    def test_absent_is_fine(self):
        assert clean_phone(None) is None


class TestCleanPositiveInt:
    def test_a_positive_int_passes_through(self):
        assert clean_positive_int(4200, label="unit cost") == 4200

    @pytest.mark.parametrize("value", [0, -1, -4200])
    def test_zero_and_below_are_refused(self, value):
        with pytest.raises(ValidationFailed) as caught:
            clean_positive_int(value, label="unit cost")
        assert caught.value.message == "unit cost must be greater than zero"

    @pytest.mark.parametrize("value", ["4200", 42.0, None, True])
    def test_only_a_real_integer_counts(self, value):
        with pytest.raises(ValidationFailed) as caught:
            clean_positive_int(value, label="unit cost")
        assert caught.value.message == "unit cost must be an integer"


class TestCleanBool:
    @pytest.mark.parametrize("value", [True, False])
    def test_booleans_pass(self, value):
        assert clean_bool(value, label="is active") is value

    @pytest.mark.parametrize("value", [1, 0, "true", None])
    def test_truthiness_is_not_enough(self, value):
        with pytest.raises(ValidationFailed) as caught:
            clean_bool(value, label="is active")
        assert caught.value.message == "is active must be true or false"


class TestFieldErrors:
    def test_no_failures_means_no_raise(self):
        errors = FieldErrors()
        assert (
            errors.collect("name", clean_text, "Rosa", label="name", max_length=120) == "Rosa"
        )
        errors.check()

    def test_all_failures_are_reported_together(self):
        errors = FieldErrors()
        errors.collect("name", clean_text, "", label="name", max_length=120)
        errors.collect("email", clean_email, "nobody")
        with pytest.raises(ValidationFailed) as caught:
            errors.check()
        assert caught.value.fields == {
            "name": "name must be between 1 and 120 characters",
            "email": "email must contain @",
        }

    def test_the_message_is_the_first_failure(self):
        errors = FieldErrors()
        errors.collect("name", clean_text, "", label="name", max_length=120)
        errors.add("phone", "phone must be between 7 and 32 characters")
        with pytest.raises(ValidationFailed) as caught:
            errors.check()
        assert caught.value.message == "name must be between 1 and 120 characters"

    def test_the_first_failure_per_field_wins(self):
        errors = FieldErrors()
        errors.add("name", "first")
        errors.add("name", "second")
        with pytest.raises(ValidationFailed) as caught:
            errors.check()
        assert caught.value.fields == {"name": "first"}
