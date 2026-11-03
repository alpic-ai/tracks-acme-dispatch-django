from acme_core.validation import FieldErrors, clean_email, clean_phone, clean_text


def clean_customer(
    *, name, service_address, contact_email=None, phone=None, notes=None
) -> dict:
    errors = FieldErrors()
    cleaned = {
        "name": errors.collect("name", clean_text, name, label="name", max_length=160),
        "contact_email": errors.collect(
            "contact_email", clean_email, contact_email, label="contact email", required=False
        ),
        "phone": errors.collect("phone", clean_phone, phone),
        "service_address": errors.collect(
            "service_address",
            clean_text,
            service_address,
            label="service address",
            max_length=240,
        ),
        "notes": errors.collect(
            "notes", clean_text, notes, label="notes", max_length=2000, required=False
        ),
    }
    errors.check()
    return cleaned
