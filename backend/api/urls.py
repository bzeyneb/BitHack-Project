from django.urls import path
from . import docs, views

urlpatterns = [
    path('', views.home, name='home'),
    path('docs/', docs.page, name='api-docs'),
    path('docs/openapi.json', docs.schema, name='api-schema'),
]
