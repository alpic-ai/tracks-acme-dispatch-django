from datetime import UTC


def timestamp(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def customer_payload(customer):
    return {
        "id": customer.pk,
        "name": customer.name,
        "contact_email": customer.contact_email,
        "phone": customer.phone,
        "service_address": customer.service_address,
        "notes": customer.notes,
        "created_at": timestamp(customer.created_at),
        "updated_at": timestamp(customer.updated_at),
    }


def technician_payload(technician):
    return {
        "id": technician.pk,
        "name": technician.name,
        "phone": technician.phone,
        "skill_tags": technician.skill_tags,
        "hourly_cost_cents": technician.hourly_cost_cents,
        "is_active": technician.is_active,
        "created_at": timestamp(technician.created_at),
        "updated_at": timestamp(technician.updated_at),
    }


def part_payload(part):
    return {
        "id": part.pk,
        "sku": part.sku,
        "name": part.name,
        "unit_cost_cents": part.unit_cost_cents,
        "unit_price_cents": part.unit_price_cents,
        "created_at": timestamp(part.created_at),
        "updated_at": timestamp(part.updated_at),
    }


def stock_level_payload(stock):
    return {
        "id": stock.pk,
        "part_id": stock.part_id,
        "quantity_on_hand": stock.quantity_on_hand,
        "part": part_payload(stock.part),
        "created_at": timestamp(stock.created_at),
        "updated_at": timestamp(stock.updated_at),
    }


def user_payload(user):
    return {
        "id": user.pk,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": timestamp(user.created_at),
        "updated_at": timestamp(user.updated_at),
    }


def appointment_payload(appointment):
    return {
        "id": appointment.pk,
        "job_id": appointment.job_id,
        "technician_id": appointment.technician_id,
        "scheduled_start": timestamp(appointment.scheduled_start),
        "scheduled_end": timestamp(appointment.scheduled_end),
        "completion_notes": appointment.completion_notes,
        "created_at": timestamp(appointment.created_at),
        "updated_at": timestamp(appointment.updated_at),
    }


def job_part_payload(job_part):
    return {
        "id": job_part.pk,
        "job_id": job_part.job_id,
        "part_id": job_part.part_id,
        "quantity": job_part.quantity,
        "unit_price_cents": job_part.unit_price_cents,
        "created_at": timestamp(job_part.created_at),
        "updated_at": timestamp(job_part.updated_at),
    }


def job_payload(job):
    return {
        "id": job.pk,
        "customer_id": job.customer_id,
        "title": job.title,
        "description": job.description,
        "priority": job.priority,
        "status": job.status,
        "created_at": timestamp(job.created_at),
        "updated_at": timestamp(job.updated_at),
    }


def job_detail_payload(job):
    invoice_record = getattr(job, "invoice_record", None)
    return {
        "id": job.pk,
        "customer_id": job.customer_id,
        "title": job.title,
        "description": job.description,
        "priority": job.priority,
        "status": job.status,
        "appointments": [
            appointment_payload(appointment)
            for appointment in job.appointments.order_by("scheduled_start", "id")
        ],
        "job_parts": [job_part_payload(job_part) for job_part in job.job_parts.order_by("id")],
        "invoice_record_id": invoice_record.pk if invoice_record else None,
        "created_at": timestamp(job.created_at),
        "updated_at": timestamp(job.updated_at),
    }


def invoice_record_payload(record):
    return {
        "id": record.pk,
        "job_id": record.job_id,
        "labor_cents": record.labor_cents,
        "parts_cents": record.parts_cents,
        "total_cents": record.total_cents,
        "line_items": record.line_items,
        "created_at": timestamp(record.created_at),
        "updated_at": timestamp(record.updated_at),
    }
