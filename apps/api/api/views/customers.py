from django.db.models import Q
from django.http import HttpResponse

from api.errors import json_response
from api.pagination import paginate
from api.serializers import customer_payload
from api.views.base import ApiView
from records.models import Customer
from records.services.customers import create_customer, delete_customer, update_customer


class CustomerList(ApiView):
    def get(self, request):
        rows = Customer.objects.order_by("id")
        query = request.GET.get("q")
        if query:
            rows = rows.filter(Q(name__icontains=query) | Q(service_address__icontains=query))
        return json_response(paginate(request, rows, customer_payload))

    def post(self, request):
        customer = create_customer(self.body(request))
        return json_response(customer_payload(customer), status=201)


class CustomerDetail(ApiView):
    def get(self, request, pk):
        return json_response(customer_payload(self.lookup(Customer, pk, "customer")))

    def patch(self, request, pk):
        customer = self.lookup(Customer, pk, "customer")
        return json_response(customer_payload(update_customer(customer, self.body(request))))

    def delete(self, request, pk):
        delete_customer(self.lookup(Customer, pk, "customer"))
        return HttpResponse(status=204)
