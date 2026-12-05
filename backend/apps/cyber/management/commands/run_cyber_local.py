from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run the private, serial ASR/OCR service without loading models in web workers"

    def handle(self, *args, **options):
        from apps.cyber.local_service import serve
        serve()
