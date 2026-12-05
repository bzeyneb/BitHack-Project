"""Swagger UI et fichier OpenAPI."""
from django.http import HttpResponse, JsonResponse

from .openapi import build

VERSION = "5.17.14"
CDN = f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{VERSION}"

PAGE = f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Documentation de l'API</title>
<link rel="stylesheet" href="{CDN}/swagger-ui.css">
</head>
<body>
<div id="swagger"></div>
<script src="{CDN}/swagger-ui-bundle.js"></script>
<script>
SwaggerUIBundle({{
  url: "openapi.json",
  dom_id: "#swagger",
  docExpansion: "list",
  requestInterceptor: (request) => {{
    const match = document.cookie.match(/(?:^|;\\s*)csrftoken=([^;]+)/)
    if (match) request.headers["X-CSRFToken"] = decodeURIComponent(match[1])
    return request
  }},
}})
</script>
</body>
</html>
"""


def page(request):
    return HttpResponse(PAGE)


def schema(request):
    return JsonResponse(build(), json_dumps_params={"ensure_ascii": False, "indent": 2})
