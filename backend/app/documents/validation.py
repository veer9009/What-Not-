"""Bounded static image parsing and pixel-only canonical documents."""
import io
import re
import struct
import warnings

from PIL import Image, ImageOps

from .policy import MAX_BYTES


def validate_filename(name):
    if (not isinstance(name, str) or not 1 <= len(name) <= 128 or name in {".", ".."}
            or name[-1] in {".", " "} or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or any(c in name for c in '/\\:<>"|?*')
            or re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", name)):
        raise ValueError("Document filename is invalid.")
    return name


def _container(raw, media):
    if media == "image/png":
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError()
        offset = 8
        while offset + 12 <= len(raw):
            size = struct.unpack("!I", raw[offset:offset+4])[0]
            kind = raw[offset+4:offset+8]
            offset += size + 12
            if offset > len(raw):
                raise ValueError()
            if kind == b"IEND":
                if size or offset != len(raw):
                    raise ValueError()
                return
        raise ValueError()
    if not raw.startswith(b"\xff\xd8"):
        raise ValueError()
    offset = 2
    entropy = False
    while offset < len(raw):
        if entropy:
            marker = raw.find(b"\xff", offset)
            if marker < 0:
                raise ValueError()
            offset = marker
        if raw[offset] != 255:
            raise ValueError()
        while offset < len(raw) and raw[offset] == 255:
            offset += 1
        if offset >= len(raw):
            raise ValueError()
        code = raw[offset]
        offset += 1
        if entropy and (code == 0 or 0xD0 <= code <= 0xD7):
            continue
        entropy = False
        if code == 0xD9:
            if offset != len(raw):
                raise ValueError()
            return
        if code in {0, 0xD8} or 0xD0 <= code <= 0xD7:
            raise ValueError()
        if offset + 2 > len(raw):
            raise ValueError()
        size = struct.unpack("!H", raw[offset:offset+2])[0]
        if size < 2 or offset + size > len(raw):
            raise ValueError()
        offset += size
        entropy = code == 0xDA
    raise ValueError()


def canonical_document(raw, content_type, category):
    try:
        if (not isinstance(raw, bytes) or not raw or len(raw) > min(MAX_BYTES, category.max_bytes)
                or content_type not in {"image/jpeg", "image/png"} or content_type not in category.formats):
            raise ValueError()
        _container(raw, content_type)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as image:
                if image.format != {"image/png": "PNG", "image/jpeg": "JPEG"}[content_type]:
                    raise ValueError()
                width, height = image.size
                if not (0 < width <= 8000 and 0 < height <= 8000 and width * height <= 16_000_000):
                    raise ValueError()
                if getattr(image, "is_animated", False) or getattr(image, "n_frames", 1) != 1:
                    raise ValueError()
                image.verify()
            with Image.open(io.BytesIO(raw)) as image:
                image.load()
                oriented = ImageOps.exif_transpose(image)
                mode = "RGBA" if content_type == "image/png" and ("A" in oriented.getbands() or "transparency" in oriented.info) else "RGB"
                converted = oriented.convert(mode)
                clean = Image.new(mode, converted.size)
                clean.paste(converted)
                output = io.BytesIO()
                clean.save(output, "PNG" if content_type == "image/png" else "JPEG")
                result = output.getvalue()
                if not result or len(result) > min(MAX_BYTES, category.max_bytes):
                    raise ValueError()
                return result, content_type
    except Exception:
        raise ValueError("Document image is invalid or exceeds the allowed limits.") from None
