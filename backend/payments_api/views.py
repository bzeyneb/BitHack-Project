from django.http import JsonResponse
from registrations.models import RegistrationCategory


def categories(request, event_id):
    items = RegistrationCategory.objects.filter(
        event_id=event_id, is_active=True)
    data = [
        {"id": c.id, "name": c.name, "label": c.get_name_display(),
         "price": str(c.price)}
        for c in items
    ]
    return JsonResponse(data, safe=False)
