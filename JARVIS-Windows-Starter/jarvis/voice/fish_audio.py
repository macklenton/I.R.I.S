import os

from fishaudio import FishAudio


class FishAudioProvider:
    """Fish Audio text-to-speech provider for IRIS."""

    MODEL = "s3-pro-free"

    def __init__(self):
        if not os.getenv("FISH_API_KEY"):
            raise RuntimeError("FISH_API_KEY is not configured.")

        self.client = FishAudio()

    def synthesize(self, text: str) -> bytes:
        text = text.strip()

        if not text:
            raise ValueError("Speech text cannot be empty.")

        if len(text) > 1000:
            raise ValueError("Text exceeds the 1000-character limit.")

        audio = self.client.tts.convert(
            text=text,
            model=self.MODEL,
        )

        return bytes(audio)
