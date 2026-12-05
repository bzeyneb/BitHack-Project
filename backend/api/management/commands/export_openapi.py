import json

from django.core.management.base import BaseCommand

from api.openapi import build


class Command(BaseCommand):
    help = "Ecrit la specification OpenAPI sur la sortie standard."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(build(), ensure_ascii=False, indent=2))
