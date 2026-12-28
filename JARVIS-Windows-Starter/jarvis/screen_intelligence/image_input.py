
from __future__ import annotations

import io
import warnings
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError


MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_IMAGE_PIXELS = 24_000_000       # 24 megapixels
MAX_IMAGE_DIMENSION = 12_000

ALLOWED_FORMATS = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
}


class ImageInputError(ValueError):
    """Raised when an uploaded image is invalid or unsupported."""


@dataclass(frozen=True)
class ValidatedImage:
    image: Image.Image
    original_format: str
    media_type: str
    width: int
    height: int


def validate_image(image_bytes: bytes) -> ValidatedImage:
    """
    Validate and normalize an image entirely in memory.

    Supported formats:
        PNG
        JPEG

    No files are written to disk.
    """

    if not isinstance(image_bytes, bytes):
        raise ImageInputError("Image data must be provided as bytes.")

    if not image_bytes:
        raise ImageInputError("The uploaded image is empty.")

    if len(image_bytes) > MAX_UPLOAD_BYTES:
        raise ImageInputError(
            "Image exceeds the maximum upload size of 10 MB."
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning,
            )

            # First pass: inspect and verify the image.
            with Image.open(io.BytesIO(image_bytes)) as source:
                image_format = source.format

                if image_format not in ALLOWED_FORMATS:
                    raise ImageInputError(
                        "Unsupported image format. "
                        "Only PNG and JPEG are accepted."
                    )

                width, height = source.size

                if width <= 0 or height <= 0:
                    raise ImageInputError(
                        "Image dimensions are invalid."
                    )

                if (
                    width > MAX_IMAGE_DIMENSION
                    or height > MAX_IMAGE_DIMENSION
                ):
                    raise ImageInputError(
                        "Image dimensions exceed the "
                        "maximum of 12,000 pixels per side."
                    )

                if width * height > MAX_IMAGE_PIXELS:
                    raise ImageInputError(
                        "Image exceeds the 24-megapixel limit."
                    )

                source.verify()

            # Second pass: decode after verification.
            with Image.open(io.BytesIO(image_bytes)) as source:
                normalized = ImageOps.exif_transpose(source)
                normalized.load()

                # Normalize color mode for consistent vision input.
                if normalized.mode in ("RGBA", "LA"):
                    rgba = normalized.convert("RGBA")
                    background = Image.new(
                        "RGB",
                        rgba.size,
                        (255, 255, 255),
                    )
                    background.paste(
                        rgba,
                        mask=rgba.getchannel("A"),
                    )
                    normalized = background
                else:
                    normalized = normalized.convert("RGB")

                normalized = normalized.copy()

                return ValidatedImage(
                    image=normalized,
                    original_format=image_format,
                    media_type=ALLOWED_FORMATS[image_format],
                    width=normalized.width,
                    height=normalized.height,
                )

    except ImageInputError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        SyntaxError,
        ValueError,
    ) as error:
        raise ImageInputError(
    "Could not process the uploaded image. "
    "Please try another PNG or JPEG image."
) from error
