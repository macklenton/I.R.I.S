import threading

import screen_brightness_control as sbc


_control_lock = threading.RLock()


def _validate_percentage(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("The percentage must be a number.")

    if not 0 <= value <= 100:
        raise ValueError("The percentage must be between 0 and 100.")

    return int(round(value))


def _get_audio_endpoint():
    """
    Support both the newer pycaw EndpointVolume interface
    and the traditional Activate/cast interface.
    """
    from pycaw.pycaw import AudioUtilities

    speakers = AudioUtilities.GetSpeakers()

    # Newer pycaw versions expose EndpointVolume directly.
    endpoint = getattr(speakers, "EndpointVolume", None)
    if endpoint is not None:
        return endpoint

    # Compatibility with the traditional pycaw interface.
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume

    interface = speakers.Activate(
        IAudioEndpointVolume._iid_,
        CLSCTX_ALL,
        None,
    )

    return cast(interface, POINTER(IAudioEndpointVolume))


def get_volume():
    try:
        with _control_lock:
            endpoint = _get_audio_endpoint()
            value = endpoint.GetMasterVolumeLevelScalar() * 100
            return int(round(value))
    except Exception as exc:
        raise RuntimeError(
            f"Could not read Windows master volume: {exc}"
        ) from exc
def mute_volume():
    try:
        with _control_lock:
            endpoint = _get_audio_endpoint()
            endpoint.SetMute(1, None)

            return {
                "level": get_volume(),
                "muted": bool(endpoint.GetMute()),
            }
    except Exception as exc:
        raise RuntimeError(
            f"Could not mute Windows master volume: {exc}"
        ) from exc


def unmute_volume():
    try:
        with _control_lock:
            endpoint = _get_audio_endpoint()
            endpoint.SetMute(0, None)

            return {
                "level": get_volume(),
                "muted": bool(endpoint.GetMute()),
            }
    except Exception as exc:
        raise RuntimeError(
            f"Could not unmute Windows master volume: {exc}"
        ) from exc

def set_volume(level):
    target = _validate_percentage(level)

    try:
        with _control_lock:
            endpoint = _get_audio_endpoint()
            endpoint.SetMasterVolumeLevelScalar(
                target / 100.0,
                None,
            )

            actual = int(round(
                endpoint.GetMasterVolumeLevelScalar() * 100
            ))

            return actual
    except Exception as exc:
        raise RuntimeError(
            f"Could not set Windows master volume: {exc}"
        ) from exc


def adjust_volume(delta):
    if isinstance(delta, bool) or not isinstance(delta, (int, float)):
        raise ValueError("The volume adjustment must be a number.")

    with _control_lock:
        current = get_volume()
        target = max(0, min(100, current + delta))
        return set_volume(target)


def get_brightness():
    try:
        with _control_lock:
            value = sbc.get_brightness(display=0)

            if isinstance(value, list):
                if not value:
                    raise RuntimeError("No brightness value was returned.")
                value = value[0]

            return int(round(float(value)))
    except Exception as exc:
        raise RuntimeError(
            f"Could not read display brightness: {exc}"
        ) from exc


def set_brightness(level):
    target = _validate_percentage(level)

    try:
        with _control_lock:
            sbc.set_brightness(target, display=0)

            # Read the display again; don't assume the requested
            # brightness was actually applied.
            actual = sbc.get_brightness(display=0)

            if isinstance(actual, list):
                if not actual:
                    raise RuntimeError(
                        "No brightness value was returned after the change."
                    )
                actual = actual[0]

            return int(round(float(actual)))
    except Exception as exc:
        raise RuntimeError(
            f"Could not set display brightness: {exc}"
        ) from exc


def adjust_brightness(delta):
    if isinstance(delta, bool) or not isinstance(delta, (int, float)):
        raise ValueError("The brightness adjustment must be a number.")

    with _control_lock:
        current = get_brightness()
        target = max(0, min(100, current + delta))
        return set_brightness(target)