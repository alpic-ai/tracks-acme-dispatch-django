"""The fixed development dataset.

Everything goes through the service layer, so the seed exercises the same rules
as a request would; a seed that violates the contract fails loudly instead of
planting bad rows.
"""

from django.contrib.auth import get_user_model

from accounts.models import ApiToken
from acme_core import Role
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.invoicing import invoice_job
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician, update_technician

DEV_PASSWORD = "dispatch-dev"
DEV_API_TOKEN = "acme-local-dev-token"

USERS = [
    ("morgan@acme-dispatch.example", "Morgan Hale", Role.ADMIN),
    ("casey@acme-dispatch.example", "Casey Brandt", Role.DISPATCHER),
]

TECHNICIANS = [
    ("Dana Reyes", "555-0102", ["hvac", "gas fitting"], 8000),
    ("Lee Fontaine", "555-0114", ["plumbing"], 7000),
    ("Priti Shah", "555-0119", ["electrical", "hvac"], 8500),
    ("Marcus Webb", "555-0126", ["hvac"], 7500),
    ("Aiko Tanaka", "555-0131", ["refrigeration", "hvac"], 9000),
    ("Owen Gallagher", "555-0142", ["plumbing", "gas fitting"], 7200),
    ("Yusuf Osman", "555-0148", ["electrical"], 8200),
    ("Carla Mendes", "555-0155", ["hvac", "plumbing"], 6800),
]

# Carla left in June; her appointment history stays on the books.
BENCHED_TECHNICIANS = [7]

CUSTOMERS = [
    (
        "Harbor Light Bakery",
        "orders@harborlight.example",
        "555-0138",
        "18 Quay St",
        "Gate code 4415",
    ),
    ("Quay Street Deli", None, "555-0143", "2 Quay St", None),
    ("Marta Jimenez", "marta.j@example.net", "555-0151", "214 Alder Ct", None),
    (
        "Fern & Frond Florists",
        "hello@fernfrond.example",
        "555-0160",
        "77 Market Row",
        "Delivery door on the alley side",
    ),
    ("Tom Okposo", "t.okposo@example.net", None, "9 Birchwood Ln", None),
    (
        "Sailmaker Brewing Co.",
        "ops@sailmakerbrewing.example",
        "555-0177",
        "401 Foundry Ave",
        "Ask for Ruth at the loading dock",
    ),
    ("Elena Petrov", None, "555-0182", "36 Cobble Hill Rd", None),
    (
        "Northgate Dental",
        "office@northgatedental.example",
        "555-0190",
        "1200 Northgate Mall, Suite 210",
        None,
    ),
    (
        "Pinewood Veterinary Clinic",
        "frontdesk@pinewoodvet.example",
        "555-0203",
        "88 Pinewood Dr",
        "Loud compressor scares the boarders; schedule before 8am",
    ),
    ("Gus Halloran", None, "555-0211", "5 Terrace Walk", None),
    (
        "The Copper Kettle Cafe",
        "kettle@copperkettle.example",
        "555-0219",
        "12 Market Row",
        None,
    ),
    (
        "Ida Lindqvist",
        "ida.l@example.net",
        "555-0224",
        "902 Larkspur Ave",
        "Key under the third planter",
    ),
    (
        "Bayside Self Storage",
        "manager@baysidestorage.example",
        "555-0230",
        "2 Harbor Access Rd",
        None,
    ),
    ("Ravi Chandran", None, None, "471 Sycamore St", None),
    (
        "Merchant's Row Books",
        "books@merchantsrow.example",
        "555-0246",
        "31 Merchant's Row",
        None,
    ),
    ("Freya Skarsgard", None, "555-0252", "66 Lighthouse Point", None),
    (
        "Anchor Fitness",
        "desk@anchorfitness.example",
        "555-0261",
        "340 Foundry Ave",
        "Pool pump room floods in heavy rain",
    ),
    ("Wren & Sons Upholstery", None, "555-0268", "15 Tannery Ln", None),
    ("Camille Dubois", "camille.d@example.net", "555-0274", "720 Orchard Heights", None),
    (
        "Overlook Apartments LLC",
        "super@overlookapts.example",
        "555-0280",
        "100 Overlook Ter",
        "Units 1-24; check with the super first",
    ),
]

# sku, name, unit cost, unit price, opening stock
PARTS = [
    ("IGN-4420", "Hot surface igniter", 850, 1299, 14),
    ("FLT-1601", "16x25 pleated filter", 240, 495, 60),
    ("FLT-2001", "20x20 pleated filter", 260, 525, 44),
    ("THR-8110", "Programmable thermostat", 3900, 5900, 9),
    ("CAP-3545", "35/5 uF dual run capacitor", 410, 895, 25),
    ("CON-2440", "24V contactor, 40A", 780, 1450, 18),
    ("BLM-1050", "Blower motor, 1/2 HP", 6400, 9900, 6),
    ("BLT-0338", "Blower belt, 38in", 190, 425, 30),
    ("GSV-2210", "Gas valve, standing pilot", 4200, 6500, 7),
    ("TCO-1180", "Thermocouple, 18in", 310, 650, 33),
    ("PRV-0750", "Pressure relief valve, 3/4in", 980, 1795, 16),
    ("ANR-4406", "Anode rod, 44in", 1450, 2495, 12),
    ("ELM-4500", "Water heater element, 4500W", 720, 1295, 21),
    ("DIP-2260", "Dip tube, 60in", 380, 795, 15),
    ("WAX-0100", "Wax ring kit", 210, 495, 40),
    ("FLP-1214", "Flapper valve, universal", 260, 550, 36),
    ("SUP-3812", "Braided supply line, 12in", 320, 675, 28),
    ("PMP-0033", "Condensate pump, 1/3 HP", 2900, 4650, 8),
    ("DRN-0058", "Drain auger cable, 5/8in", 1600, 2750, 5),
    ("BRK-2015", "Breaker, 20A single pole", 480, 950, 24),
    ("BRK-2030", "Breaker, 30A double pole", 890, 1595, 14),
    ("GFI-1520", "GFCI outlet, 15A", 1150, 1995, 22),
    ("RLY-9081", "Fan relay", 620, 1150, 19),
    ("TXV-0225", "Thermostatic expansion valve", 3300, 5250, 6),
    ("DCT-0808", "Duct collar, 8in", 340, 695, 26),
]

JOBS = [
    {
        "customer": 0,
        "title": "Furnace not igniting",
        "description": "Pilot light out, customer reports clicking",
        "priority": "urgent",
        "status": "invoiced",
        "appointments": [(0, "2025-03-12T13:00:00Z", "2025-03-12T14:30:00Z")],
        "parts": [("IGN-4420", 3)],
    },
    {
        "customer": 5,
        "title": "Walk-in cooler icing over",
        "description": "Evaporator coil frosted solid by Friday close",
        "status": "invoiced",
        "appointments": [(4, "2025-05-10T09:00:00Z", "2025-05-10T11:00:00Z")],
        "parts": [("TXV-0225", 1), ("CAP-3545", 1)],
    },
    {
        "customer": 8,
        "title": "Compressor short cycling",
        "status": "invoiced",
        "appointments": [(3, "2025-05-06T09:00:00Z", "2025-05-06T10:30:00Z")],
        "parts": [("CAP-3545", 1)],
    },
    {
        "customer": 12,
        "title": "No hot water",
        "description": "Tank is twelve years old; element suspected",
        "priority": "urgent",
        "status": "invoiced",
        "appointments": [(1, "2025-05-07T08:00:00Z", "2025-05-07T09:30:00Z")],
        "parts": [("ELM-4500", 1), ("ANR-4406", 1)],
    },
    {
        "customer": 19,
        "title": "Hall radiator cold, unit 12",
        "priority": "low",
        "status": "invoiced",
        "appointments": [(5, "2025-05-08T13:00:00Z", "2025-05-08T15:00:00Z")],
    },
    {
        "customer": 1,
        "title": "Panel breaker tripping",
        "description": "Trips whenever the slicer and the case run together",
        "status": "invoiced",
        "appointments": [(6, "2025-05-04T10:00:00Z", "2025-05-04T12:00:00Z")],
        "parts": [("BRK-2015", 2)],
    },
    {
        "customer": 14,
        "title": "Rooftop unit fan noisy",
        "status": "invoiced",
        "appointments": [
            (2, "2025-05-09T09:00:00Z", "2025-05-09T11:00:00Z"),
            (0, "2025-05-09T09:00:00Z", "2025-05-09T11:00:00Z"),
        ],
        "parts": [("BLT-0338", 1), ("RLY-9081", 1)],
    },
    {
        "customer": 2,
        "title": "Furnace igniter replacement",
        "description": "Same igniter fault as the bakery unit",
        "priority": "urgent",
        "status": "completed",
        "appointments": [(0, "2025-05-12T13:00:00Z", "2025-05-12T14:30:00Z")],
        "parts": [("IGN-4420", 3)],
    },
    {
        "customer": 6,
        "title": "Kitchen sink backing up",
        "status": "completed",
        "appointments": [(5, "2025-05-13T09:00:00Z", "2025-05-13T11:30:00Z")],
    },
    {
        "customer": 9,
        "title": "Water heater relief valve dripping",
        "status": "completed",
        "appointments": [(1, "2025-05-14T10:00:00Z", "2025-05-14T11:00:00Z")],
        "parts": [("PRV-0750", 1)],
    },
    {
        "customer": 15,
        "title": "Thermostat screen blank",
        "priority": "low",
        "status": "completed",
        "appointments": [(2, "2025-05-15T14:00:00Z", "2025-05-15T15:00:00Z")],
        "parts": [("THR-8110", 1)],
    },
    {
        "customer": 3,
        "title": "Cooler compressor hums, won't start",
        "priority": "urgent",
        "status": "completed",
        "appointments": [(4, "2025-05-16T08:30:00Z", "2025-05-16T10:30:00Z")],
        "parts": [("CAP-3545", 1), ("CON-2440", 1)],
    },
    {
        "customer": 17,
        "title": "Workshop outlets dead",
        "status": "completed",
        "appointments": [(6, "2025-05-17T09:00:00Z", "2025-05-17T10:00:00Z")],
        "parts": [("GFI-1520", 2)],
    },
    {
        "customer": 5,
        "title": "Boiler pilot won't stay lit",
        "status": "in_progress",
        "appointments": [(0, "2025-05-19T09:00:00Z", "2025-05-19T11:00:00Z")],
        "parts": [("TCO-1180", 1)],
    },
    {
        "customer": 8,
        "title": "Kennel AC blowing warm",
        "priority": "urgent",
        "status": "in_progress",
        "appointments": [(3, "2025-05-20T07:30:00Z", "2025-05-20T09:30:00Z")],
    },
    {
        "customer": 10,
        "title": "Espresso machine trips breaker",
        "status": "in_progress",
        "appointments": [(6, "2025-05-21T09:00:00Z", "2025-05-21T10:30:00Z")],
        "parts": [("BRK-2015", 1)],
    },
    {
        "customer": 12,
        "title": "Unit 8 door heater dead",
        "priority": "low",
        "status": "in_progress",
        "appointments": [(2, "2025-05-22T13:00:00Z", "2025-05-22T14:00:00Z")],
    },
    {
        "customer": 0,
        "title": "Proofing room too cold",
        "status": "in_progress",
        "appointments": [(0, "2025-05-23T09:00:00Z", "2025-05-23T12:00:00Z")],
        "parts": [("DCT-0808", 2)],
    },
    {
        "customer": 16,
        "title": "Pool pump room dehumidifier",
        "status": "in_progress",
        "appointments": [(4, "2025-05-24T10:00:00Z", "2025-05-24T12:00:00Z")],
        "parts": [("PMP-0033", 1)],
    },
    {
        "customer": 1,
        "title": "Deli case running warm",
        "priority": "urgent",
        "status": "scheduled",
        "appointments": [(4, "2025-06-02T08:00:00Z", "2025-06-02T10:00:00Z")],
    },
    {
        "customer": 13,
        "title": "Bathroom faucet drip",
        "priority": "low",
        "status": "scheduled",
        "appointments": [(1, "2025-06-03T09:00:00Z", "2025-06-03T10:00:00Z")],
    },
    {
        "customer": 19,
        "title": "Unit 4 baseboard heater",
        "status": "scheduled",
        "appointments": [(5, "2025-06-04T13:00:00Z", "2025-06-04T15:00:00Z")],
    },
    {
        "customer": 5,
        "title": "Taproom vent hood balance",
        "status": "scheduled",
        "appointments": [
            (3, "2025-06-05T09:00:00Z", "2025-06-05T11:00:00Z"),
            (2, "2025-06-05T09:00:00Z", "2025-06-05T11:00:00Z"),
        ],
    },
    {
        "customer": 7,
        "title": "Sterilizer circuit upgrade",
        "status": "scheduled",
        "appointments": [(6, "2025-06-06T08:00:00Z", "2025-06-06T12:00:00Z")],
    },
    {
        "customer": 1,
        "title": "Ice maker water line",
        "status": "scheduled",
        "appointments": [(1, "2025-06-07T10:00:00Z", "2025-06-07T11:30:00Z")],
    },
    {
        "customer": 11,
        "title": "Attic fan rattle",
        "priority": "low",
        "status": "scheduled",
        "appointments": [(3, "2025-06-09T09:00:00Z", "2025-06-09T10:00:00Z")],
    },
    {
        "customer": 14,
        "title": "Back office mini-split",
        "status": "scheduled",
        "appointments": [(4, "2025-06-10T14:00:00Z", "2025-06-10T16:00:00Z")],
    },
    {
        "customer": 2,
        "title": "Spring furnace tune-up",
        "priority": "low",
        "status": "requested",
    },
    {"customer": 5, "title": "Glycol chiller estimate", "status": "requested"},
    {"customer": 9, "title": "Garage subpanel addition", "status": "requested"},
    {
        "customer": 15,
        "title": "Heat pump consultation",
        "priority": "low",
        "status": "requested",
    },
    {
        "customer": 6,
        "title": "Laundry room tap replacement",
        "priority": "low",
        "status": "requested",
    },
    {"customer": 12, "title": "Gate heater for unit row B", "status": "requested"},
    {
        "customer": 3,
        "title": "Walk-in floral cooler cleaning",
        "priority": "low",
        "status": "requested",
    },
    {
        "customer": 8,
        "title": "No heat in exam room 2",
        "priority": "urgent",
        "status": "requested",
    },
    {"customer": 10, "title": "Replace kettle boiler", "status": "cancelled", "path": ()},
    {
        "customer": 17,
        "title": "Loading dock heater",
        "status": "cancelled",
        "appointments": [(7, "2025-06-11T09:00:00Z", "2025-06-11T11:00:00Z")],
        "path": ("scheduled",),
    },
    {"customer": 1, "title": "Awning outlet", "status": "cancelled", "path": ()},
    {
        "customer": 16,
        "title": "Sauna heater rewire",
        "status": "cancelled",
        "appointments": [(7, "2025-06-12T09:00:00Z", "2025-06-12T11:00:00Z")],
        "path": ("scheduled",),
    },
    {
        "customer": 19,
        "title": "Unit 9 window AC",
        "status": "cancelled",
        "appointments": [(3, "2025-06-13T09:00:00Z", "2025-06-13T10:00:00Z")],
        "path": ("scheduled", "in_progress"),
    },
]

_PATHS = {
    "requested": (),
    "scheduled": ("scheduled",),
    "in_progress": ("scheduled", "in_progress"),
    "completed": ("scheduled", "in_progress", "completed"),
    "invoiced": ("scheduled", "in_progress", "completed"),
}


def _build_job(spec, customers, technicians, parts):
    job = create_job(
        {
            "customer_id": customers[spec["customer"]].pk,
            "title": spec["title"],
            "description": spec.get("description"),
            "priority": spec.get("priority", "normal"),
        }
    )
    for technician_index, start, end in spec.get("appointments", ()):
        create_appointment(
            {
                "job_id": job.pk,
                "technician_id": technicians[technician_index].pk,
                "scheduled_start": start,
                "scheduled_end": end,
            }
        )
    status = spec["status"]
    path = spec.get("path", _PATHS.get(status))
    for target in path:
        transition_job(job, target)
        if target == "in_progress":
            for sku, quantity in spec.get("parts", ()):
                add_job_part(job, {"part_id": parts[sku].pk, "quantity": quantity})
    if status == "cancelled":
        transition_job(job, "cancelled")
    elif status == "invoiced":
        invoice_job(job)
    return job


def load():
    admin = None
    for email, name, role in USERS:
        user = get_user_model().objects.create_user(
            email, name, password=DEV_PASSWORD, role=role
        )
        admin = admin or (user if role == Role.ADMIN else None)
    ApiToken.objects.create(
        user=admin, name="local development", token_hash=ApiToken.digest(DEV_API_TOKEN)
    )

    technicians = [
        create_technician(
            {"name": name, "phone": phone, "skill_tags": tags, "hourly_cost_cents": rate}
        )
        for name, phone, tags, rate in TECHNICIANS
    ]
    customers = [
        create_customer(
            {
                "name": name,
                "contact_email": email,
                "phone": phone,
                "service_address": address,
                "notes": notes,
            }
        )
        for name, email, phone, address, notes in CUSTOMERS
    ]
    parts = {}
    for sku, name, cost, price, opening in PARTS:
        part = create_part(
            {"sku": sku, "name": name, "unit_cost_cents": cost, "unit_price_cents": price}
        )
        adjust_stock(part, opening)
        parts[sku] = part

    jobs = [_build_job(spec, customers, technicians, parts) for spec in JOBS]

    for index in BENCHED_TECHNICIANS:
        update_technician(technicians[index], {"is_active": False})

    return {
        "users": len(USERS),
        "technicians": len(technicians),
        "customers": len(customers),
        "parts": len(parts),
        "jobs": len(jobs),
    }
