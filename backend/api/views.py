
from django.http import JsonResponse

def home(request):
    return JsonResponse({
        "message": "Welcome to BitHack 2.0 API!",
        "status": "success",
        "team": "BitHack Team"
    })
