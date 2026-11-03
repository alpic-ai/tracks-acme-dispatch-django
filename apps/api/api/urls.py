from django.urls import path, re_path

from api.views import (
    appointments,
    customers,
    invoices,
    job_parts,
    jobs,
    parts,
    technicians,
    users,
)
from api.views.base import fallback

urlpatterns = [
    path("users", users.UserList.as_view()),
    path("users/<int:pk>", users.UserDetail.as_view()),
    path("jobs/<int:pk>/parts", job_parts.JobPartCreate.as_view()),
    path("jobs/<int:pk>/invoice", invoices.JobInvoice.as_view()),
    path("job-parts/<int:pk>", job_parts.JobPartDetail.as_view()),
    path("invoice-records", invoices.InvoiceRecordList.as_view()),
    path("invoice-records/<int:pk>", invoices.InvoiceRecordDetail.as_view()),
    path("appointments", appointments.AppointmentList.as_view()),
    path("appointments/<int:pk>", appointments.AppointmentDetail.as_view()),
    path("jobs", jobs.JobList.as_view()),
    path("jobs/<int:pk>", jobs.JobDetail.as_view()),
    path("jobs/<int:pk>/transition", jobs.JobTransition.as_view()),
    path("parts", parts.PartList.as_view()),
    path("parts/<int:pk>", parts.PartDetail.as_view()),
    path("stock-levels", parts.StockLevelList.as_view()),
    path("stock-levels/<int:part_id>/adjust", parts.StockAdjust.as_view()),
    path("customers", customers.CustomerList.as_view()),
    path("customers/<int:pk>", customers.CustomerDetail.as_view()),
    path("technicians", technicians.TechnicianList.as_view()),
    path("technicians/<int:pk>", technicians.TechnicianDetail.as_view()),
    re_path(r"^.*$", fallback),
]
