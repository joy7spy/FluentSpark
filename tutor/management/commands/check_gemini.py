from django.core.management.base import BaseCommand
from tutor.gemini import GeminiError, generate, is_configured


class Command(BaseCommand):
    help = "Tests the Gemini connection using GEMINI_API_KEY from your .env file."

    def handle(self, *args, **opts):
        if not is_configured():
            self.stderr.write("GEMINI_API_KEY is missing or still the placeholder. Edit your .env file.")
            return
        try:
            self.stdout.write("Gemini says: " + generate("Reply with exactly: FluentSpark connection OK", max_tokens=50))
        except GeminiError as e:
            self.stderr.write(f"Gemini test failed: {e}")
