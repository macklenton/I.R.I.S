import json
import logging
import threading
from pathlib import Path

import sounddevice as sd
from vosk import Model, KaldiRecognizer

logger = logging.getLogger("iris.voice.recognition")


class LocalSpeechRecognizer:
    """Capture microphone audio and transcribe it locally with Vosk."""

    SAMPLE_RATE = 16000
    CHANNELS = 1
    DEVICE = 1

    MODEL_PATH = (
        Path(__file__).resolve().parents[2]
        / "models"
        / "vosk-model-small-en-us-0.15"
    )

    def __init__(self):
        self._model = None
        self._recognizer = None
        self._stream = None
        self._lock = threading.RLock()
        self._recognized = []
        self.is_listening = False

    def _load_model(self):
        if self._model is not None:
            return

        if not self.MODEL_PATH.is_dir():
            raise RuntimeError("The local Vosk speech model was not found.")

        logger.info("Loading the local Vosk speech model...")
        self._model = Model(str(self.MODEL_PATH))
        logger.info("Vosk speech model loaded.")

    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            logger.warning("Microphone status: %s", status)

        if self._recognizer is None:
            return

        try:
            audio_data = indata.tobytes()

            if self._recognizer.AcceptWaveform(audio_data):
                result = json.loads(self._recognizer.Result())
                text = result.get("text", "").strip()

                if text:
                    with self._lock:
                        self._recognized.append(text)

        except Exception:
            logger.exception("Local speech recognition callback failed.")

    def start(self):
        with self._lock:
            if self.is_listening:
                return {"ok": True, "message": "Already listening."}

            self._load_model()

            self._recognized = []
            self._recognizer = KaldiRecognizer(
                self._model,
                self.SAMPLE_RATE,
            )

            try:
                self._stream = sd.InputStream(
                    device=self.DEVICE,
                    samplerate=self.SAMPLE_RATE,
                    channels=self.CHANNELS,
                    dtype="int16",
                    blocksize=8000,
                    callback=self._audio_callback,
                )

                self._stream.start()
                self.is_listening = True

                logger.info("IRIS microphone listening started.")

                return {
                    "ok": True,
                    "message": "IRIS is listening.",
                }

            except Exception:
                self._stream = None
                self._recognizer = None
                self.is_listening = False
                logger.exception("Could not start microphone capture.")
                raise RuntimeError(
                    "IRIS could not access the microphone. "
                    "Check microphone permissions and device availability."
                )

    def stop(self):
        with self._lock:
            if not self.is_listening or self._stream is None:
                return ""

            stream = self._stream

            try:
                stream.stop()
                stream.close()

                final_result = json.loads(
                    self._recognizer.FinalResult()
                )

                final_text = final_result.get("text", "").strip()

                if final_text:
                    self._recognized.append(final_text)

                transcript = " ".join(self._recognized).strip()

                logger.info("IRIS microphone listening stopped.")

                return transcript

            finally:
                self._stream = None
                self._recognizer = None
                self.is_listening = False
                self._recognized = []
