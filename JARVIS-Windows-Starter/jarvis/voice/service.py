
import logging
import os
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

from .fish_audio import FishAudioProvider


logger = logging.getLogger("iris.voice")

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MICROPHONE_DEVICE = int(os.getenv("IRIS_MIC_DEVICE", "1"))

SAMPLE_RATE = 16000
CHANNELS = 1
BLOCK_SIZE = 4000

AUDIO_QUEUE_SIZE = 100
EVENT_QUEUE_SIZE = 50

WHISPER_MODEL_SIZE = os.getenv(
    "IRIS_WHISPER_MODEL", "small.en"
)

WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

WHISPER_CPU_THREADS = int(
    os.getenv("IRIS_WHISPER_CPU_THREADS", "4")
)

COMMAND_TIMEOUT_SECONDS = 15

# Audio segmentation configuration.
SILENCE_BLOCKS = 3
MIN_SPEECH_SECONDS = 0.5
MAX_SPEECH_SECONDS = 8.0

# Microphone activity detection.
# These thresholds can be adjusted after testing.
SPEECH_RMS_THRESHOLD = 220
SPEECH_PEAK_THRESHOLD = 1100

# Recognition context: common IRIS computer commands.
RECOGNITION_PROMPT = (
    "IRIS computer assistant. "
    "Computer commands include open, close, launch, "
    "start, stop, search, find, browse, visit, "
    "Chrome, Google Chrome, Firefox, Edge, "
    "Netflix, YouTube, GitHub, Google, "
    "folder, file, desktop, downloads, documents, "
    "applications, settings, shutdown, "
    "Hey IRIS, Hello IRIS."
)


class VoiceService:
    """Continuous Faster-Whisper recognition and Fish Audio TTS."""

    WAKE_PHRASES = (
        "hey iris",
        "hello iris",
    )

    SHUTDOWN_PHRASES = (
        "iris shutdown",
        "iris shut down",
    )

    def __init__(self):
        self.activation_mode = "wake_word"

        self.processing_mode = (
            "faster_whisper_local_recognition_cloud_tts"
        )

        self.wake_phrase = "Hey IRIS / Hello IRIS"

        self.is_listening = False
        self.phase = "idle"

        self.provider_name = "fish_audio"
        self.model = FishAudioProvider.MODEL
        self.provider = None

        self.last_error = None
        self.recognition_error = None

        self.recognition_model = None

        self._stream = None
        self._worker = None

        self._audio_queue = queue.Queue(
            maxsize=AUDIO_QUEUE_SIZE
        )

        self._events = queue.Queue(
            maxsize=EVENT_QUEUE_SIZE
        )

        self._lock = threading.RLock()
        self._stop_event = threading.Event()

        self._awaiting_command = False
        self._command_deadline = 0.0

        self._wake_armed = False

        self._initialize_provider()
        self._initialize_recognition()

    # -----------------------------------------------------
    # INITIALIZATION
    # -----------------------------------------------------

    def _initialize_provider(self):
        if not os.getenv("FISH_API_KEY"):
            self.last_error = (
                "Fish Audio API key is not configured."
            )
            logger.warning(self.last_error)
            return

        try:
            self.provider = FishAudioProvider()
            self.last_error = None

            logger.info(
                "IRIS Fish Audio provider initialized."
            )

        except Exception:
            self.last_error = (
                "Fish Audio provider initialization failed."
            )
            logger.exception(self.last_error)

    def _initialize_recognition(self):
        try:
            logger.info(
                "Loading Faster-Whisper model: %s",
                WHISPER_MODEL_SIZE,
            )

            self.recognition_model = WhisperModel(
                WHISPER_MODEL_SIZE,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE_TYPE,
                cpu_threads=WHISPER_CPU_THREADS,
                num_workers=1,
            )

            self.recognition_error = None

            logger.info(
                "Faster-Whisper initialized successfully. "
                "Model=%s Device=%s Compute=%s Threads=%s",
                WHISPER_MODEL_SIZE,
                WHISPER_DEVICE,
                WHISPER_COMPUTE_TYPE,
                WHISPER_CPU_THREADS,
            )

        except Exception as error:
            self.recognition_model = None

            self.recognition_error = str(error)

            logger.exception(
                "Faster-Whisper initialization failed."
            )

    # -----------------------------------------------------
    # TEXT PROCESSING
    # -----------------------------------------------------

    @staticmethod
    def _normalize(text):
        text = str(text).lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)

        return " ".join(text.split())

    def _put_event(self, event):
        try:
            self._events.put_nowait(event)

        except queue.Full:
            logger.warning(
                "IRIS event queue is full; dropping event."
            )

    def get_next_event(self):
        try:
            return self._events.get_nowait()

        except queue.Empty:
            return None

    def _clear_audio_queue(self):
        while True:
            try:
                self._audio_queue.get_nowait()

            except queue.Empty:
                break

    def _reset_recognition_state(self):
        self._awaiting_command = False
        self._command_deadline = 0.0
        self._wake_armed = False

    # -----------------------------------------------------
    # MICROPHONE
    # -----------------------------------------------------

    def _audio_callback(
        self,
        indata,
        frames,
        time_info,
        status,
    ):
        if status:
            logger.warning(
                "Microphone status: %s",
                status,
            )

        if self._stop_event.is_set():
            return

        audio = indata.copy().tobytes()

        try:
            self._audio_queue.put_nowait(audio)

        except queue.Full:
            try:
                self._audio_queue.get_nowait()

            except queue.Empty:
                pass

            try:
                self._audio_queue.put_nowait(audio)

            except queue.Full:
                logger.warning(
                    "IRIS audio queue is full."
                )

    def start_listening(self):
        """Start continuous microphone capture."""

        with self._lock:

            if self.recognition_model is None:
                raise RuntimeError(
                    self.recognition_error
                    or "Faster-Whisper is unavailable."
                )

            if self.is_listening:
                return {
                    "ok": True,
                    "is_listening": True,
                    "phase": self.phase,
                    "message": "IRIS is already listening.",
                }

            self._stop_event.clear()
            self._reset_recognition_state()
            self._clear_audio_queue()

            try:
                logger.info(
                    "Opening microphone device %s at %s Hz.",
                    MICROPHONE_DEVICE,
                    SAMPLE_RATE,
                )

                self._stream = sd.InputStream(
                    device=MICROPHONE_DEVICE,
                    samplerate=SAMPLE_RATE,
                    channels=CHANNELS,
                    dtype="int16",
                    blocksize=BLOCK_SIZE,
                    callback=self._audio_callback,
                )

                self._stream.start()

                self._worker = threading.Thread(
                    target=self._recognition_loop,
                    name="IRIS-Recognition",
                    daemon=True,
                )

                self._worker.start()

                self.is_listening = True
                self.phase = "standby"
                self.last_error = None

                logger.info(
                    "IRIS continuous listening started."
                )

                return {
                    "ok": True,
                    "is_listening": True,
                    "phase": self.phase,
                    "message": (
                        "IRIS is listening for "
                        "Hey IRIS or Hello IRIS."
                    ),
                }

            except Exception as error:
                self._stop_event.set()

                if self._stream is not None:
                    try:
                        self._stream.close()

                    except Exception:
                        logger.exception(
                            "Microphone cleanup failed."
                        )

                self._stream = None
                self._worker = None

                self.is_listening = False
                self.phase = "error"
                self.last_error = str(error)

                logger.exception(
                    "Could not start microphone capture."
                )

                raise RuntimeError(
                    f"Could not open microphone device "
                    f"{MICROPHONE_DEVICE}: {error}"
                ) from error

    # -----------------------------------------------------
    # AUDIO SEGMENTATION
    # -----------------------------------------------------

    @staticmethod
    def _audio_level(audio_bytes):
        samples = np.frombuffer(
            audio_bytes,
            dtype=np.int16,
        )

        if samples.size == 0:
            return 0.0, 0

        samples_float = samples.astype(np.float32)

        rms = float(
            np.sqrt(
                np.mean(samples_float * samples_float)
            )
        )

        peak = int(
            np.max(np.abs(samples.astype(np.int32)))
        )

        return rms, peak

    def _is_speech(self, audio_bytes):
        rms, peak = self._audio_level(audio_bytes)

        return (
            rms >= SPEECH_RMS_THRESHOLD
            or peak >= SPEECH_PEAK_THRESHOLD
        )

    # -----------------------------------------------------
    # FASTER-WHISPER TRANSCRIPTION
    # -----------------------------------------------------

    def _transcribe_audio(self, audio_bytes):
        """Transcribe one complete speech segment."""

        samples = np.frombuffer(
            audio_bytes,
            dtype=np.int16,
        )

        if samples.size == 0:
            return ""

        audio = samples.astype(np.float32) / 32768.0

        try:
            segments, info = (
                self.recognition_model.transcribe(
                    audio,
                    language="en",
                    task="transcribe",
                    beam_size=1,
                    best_of=1,
                    temperature=0,
                    condition_on_previous_text=False,
                    initial_prompt=RECOGNITION_PROMPT,
                    vad_filter=False,
                    no_speech_threshold=0.6,
                    log_prob_threshold=-1.0,
                    compression_ratio_threshold=2.4,
                )
            )

            # Faster-Whisper returns a lazy generator.
            # Consume it to complete transcription.
            transcript = " ".join(
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            )

            transcript = self._normalize(transcript)

            if transcript:
                logger.info(
                    "IRIS recognized speech: %s",
                    transcript,
                )

            return transcript

        except Exception:
            logger.exception(
                "Faster-Whisper transcription failed."
            )

            return ""

    # -----------------------------------------------------
    # CONTINUOUS RECOGNITION WORKER
    # -----------------------------------------------------

    def _recognition_loop(self):
        logger.info(
            "IRIS Faster-Whisper recognition worker started."
        )

        pre_roll = deque(maxlen=3)

        speech_frames = []
        silence_count = 0

        speech_active = False

        while not self._stop_event.is_set():

            try:
                audio = self._audio_queue.get(
                    timeout=0.25
                )

            except queue.Empty:
                self._check_command_timeout()
                continue

            try:
                is_speech = self._is_speech(audio)

                if not speech_active:

                    if is_speech:
                        speech_active = True

                        speech_frames = list(pre_roll)
                        speech_frames.append(audio)

                        silence_count = 0

                    else:
                        pre_roll.append(audio)

                else:
                    speech_frames.append(audio)

                    if is_speech:
                        silence_count = 0

                    else:
                        silence_count += 1

                    duration = (
                        len(speech_frames)
                        * BLOCK_SIZE
                        / SAMPLE_RATE
                    )

                    finished = (
                        silence_count >= SILENCE_BLOCKS
                        or duration >= MAX_SPEECH_SECONDS
                    )

                    if finished:
                        if duration >= MIN_SPEECH_SECONDS:
                            audio_segment = b"".join(
                                speech_frames
                            )

                            transcript = (
                                self._transcribe_audio(
                                    audio_segment
                                )
                            )

                            if transcript:
                                self._process_transcript(
                                    transcript
                                )

                        speech_frames = []
                        silence_count = 0
                        speech_active = False
                        pre_roll.clear()

                self._check_command_timeout()

            except Exception:
                logger.exception(
                    "IRIS recognition worker error."
                )

        logger.info(
            "IRIS Faster-Whisper recognition worker stopped."
        )

    def _check_command_timeout(self):
        if not self._awaiting_command:
            return

        if time.monotonic() <= self._command_deadline:
            return

        logger.info(
            "IRIS command listening window expired."
        )

        self._awaiting_command = False
        self._wake_armed = False
        self.phase = "standby"

    # -----------------------------------------------------
    # WAKE PHRASE DETECTION
    # -----------------------------------------------------

    def _activate_wake(self, phrase):
        if self._wake_armed:
            return

        self._wake_armed = True
        self._awaiting_command = True

        self._command_deadline = (
            time.monotonic()
            + COMMAND_TIMEOUT_SECONDS
        )

        self.phase = "listening_for_command"

        self._put_event({
            "type": "wake_detected",
            "phrase": phrase,
        })

        logger.info(
            "IRIS wake phrase detected: %s",
            phrase,
        )

    # -----------------------------------------------------
    # COMPLETED SPEECH
    # -----------------------------------------------------
    def _process_transcript(self, transcript):
        """
        Process completed speech.

        IRIS remains in standby until a recognized utterance
        begins with an accepted wake phrase.

        Supports:
            Hey IRIS
            Hello IRIS
            Hey IRIS open Chrome
            Hello IRIS search YouTube

        Also accepts a separate command after wake activation.
        """

        transcript = self._normalize(transcript)

        if not transcript:
            return

        logger.info(
            "IRIS recognized speech: %s",
            transcript,
        )

        # -------------------------------------------------
        # SHUTDOWN DETECTION
        # -------------------------------------------------

        for phrase in self.SHUTDOWN_PHRASES:

            if (
                transcript == phrase
                or transcript.startswith(phrase + " ")
            ):

                self._handle_shutdown()
                return

        # -------------------------------------------------
        # WAKE PHRASE DETECTION
        # -------------------------------------------------

                # -------------------------------------------------
        # WAKE PHRASE DETECTION
        # -------------------------------------------------

        wake_match = re.match(
            r"^(?:(?:hey|hello|hi)\s+iris\s*)+(.*)$",
            transcript,
        )

        if wake_match:

            detected_phrase = "hey iris"

            remainder = (
                wake_match.group(1) or ""
            ).strip()

            self._activate_wake(detected_phrase)

            if remainder:

                repeated_wake_only = re.fullmatch(
                    r"(?:(?:hey|hello|hi)\s+iris\s*)+",
                    remainder,
                )

                if not repeated_wake_only:
                    self._process_command(remainder)

            return

        # -------------------------------------------------
        # COMMAND CAPTURE
        # -------------------------------------------------

        if self._awaiting_command:

            if time.monotonic() <= self._command_deadline:

                self._process_command(transcript)
                return

            # Command window expired.
            self._awaiting_command = False
            self._wake_armed = False

            self._command_deadline = 0.0

            self.phase = "standby"

            logger.info(
                "IRIS returned to wake-word standby."
            )
    # -----------------------------------------------------
    # COMMAND EVENTS
    # -----------------------------------------------------

    def _process_command(self, command):
        command = self._normalize(command)

        if not command:
            return

        for phrase in self.SHUTDOWN_PHRASES:
            if phrase in command:
                self._handle_shutdown()
                return

        self._awaiting_command = False
        self._wake_armed = False
        self._command_deadline = 0.0

        self.phase = "processing"

        self._put_event({
            "type": "command",
            "transcript": command,
        })

        logger.info(
            "IRIS voice command received: %s",
            command,
        )

    # -----------------------------------------------------
    # SHUTDOWN
    # -----------------------------------------------------

    def _handle_shutdown(self):
        if self.phase == "shutdown_requested":
            return

        logger.info(
            "IRIS voice shutdown phrase detected."
        )

        self._awaiting_command = False
        self._wake_armed = False

        self.phase = "shutdown_requested"

        self._put_event({
            "type": "shutdown",
            "transcript": "iris shutdown",
        })

        # Do not terminate the Python process here.
        self.stop_listening()

        self.phase = "shutdown_requested"

    # -----------------------------------------------------
    # APPLICATION STATE
    # -----------------------------------------------------

    def set_phase(self, phase):
        allowed = {
            "standby",
            "listening_for_command",
            "processing",
            "speaking",
            "shutdown_requested",
            "error",
            "idle",
        }

        if phase in allowed:
            self.phase = phase

    def get_status(self):
        return {
            "ok": True,
            "service": "iris_voice",
            "provider": self.provider_name,
            "model": self.model,
            "recognition_engine": "faster-whisper",
            "recognition_model": WHISPER_MODEL_SIZE,
            "recognition_device": WHISPER_DEVICE,
            "recognition_compute_type": (
                WHISPER_COMPUTE_TYPE
            ),
            "activation_mode": self.activation_mode,
            "processing_mode": self.processing_mode,
            "wake_phrase": self.wake_phrase,
            "is_listening": self.is_listening,
            "phase": self.phase,
            "is_available": (
                self.recognition_model is not None
                or self.provider is not None
            ),
            "components": {
                "wake_word": (
                    "online"
                    if self.recognition_model is not None
                    else "unavailable"
                ),
                "speech_recognition": (
                    "online"
                    if self.recognition_model is not None
                    else "unavailable"
                ),
                "microphone": (
                    "listening"
                    if self.is_listening
                    else "idle"
                ),
                "text_to_speech": (
                    "online"
                    if self.provider is not None
                    else "unavailable"
                ),
            },
            "recognition_error": self.recognition_error,
            "error": self.last_error,
        }

    # -----------------------------------------------------
    # FISH AUDIO
    # -----------------------------------------------------

    def speak(self, text: str) -> bytes:
        if self.provider is None:
            raise RuntimeError(
                "Fish Audio is unavailable. "
                "Check FISH_API_KEY."
            )

        try:
            return self.provider.synthesize(text)

        except Exception:
            logger.exception(
                "IRIS Fish Audio speech generation failed."
            )

            raise RuntimeError(
                "IRIS could not generate speech. "
                "Check the backend logs."
            )

    # -----------------------------------------------------
    # CLEANUP
    # -----------------------------------------------------

    def stop_listening(self):
        with self._lock:
            self._stop_event.set()

            stream = self._stream
            worker = self._worker

            self._stream = None
            self._worker = None

            self.is_listening = False

            if self.phase != "shutdown_requested":
                self.phase = "idle"

        if stream is not None:
            try:
                stream.stop()

            except Exception:
                logger.exception(
                    "Could not stop microphone stream."
                )

            finally:
                try:
                    stream.close()

                except Exception:
                    logger.exception(
                        "Could not close microphone stream."
                    )

        if (
            worker is not None
            and worker is not threading.current_thread()
        ):
            worker.join(timeout=3)

        logger.info(
            "IRIS microphone listening stopped."
        )

        return {
            "ok": True,
            "is_listening": False,
            "phase": self.phase,
            "message": "IRIS listening stopped.",
        }

    def close(self):
        self.stop_listening()

        logger.info(
            "IRIS voice service closed."
        )
