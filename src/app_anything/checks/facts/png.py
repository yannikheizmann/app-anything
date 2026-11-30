import struct
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePosixPath

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_COLOR_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


class PngError(ValueError):
    pass


class PngImage:
    __slots__ = (
        "bit_depth",
        "color_type",
        "height",
        "interlaced",
        "palette",
        "pixels",
        "transparency",
        "width",
    )

    def __init__(
        self,
        width: int,
        height: int,
        bit_depth: int,
        color_type: int,
        interlaced: bool,
        pixels: bytes,
        palette: bytes,
        transparency: bytes,
    ) -> None:
        self.width = width
        self.height = height
        self.bit_depth = bit_depth
        self.color_type = color_type
        self.interlaced = interlaced
        self.pixels = pixels
        self.palette = palette
        self.transparency = transparency


@dataclass
class _PngChunks:
    width: int = 0
    height: int = 0
    bit_depth: int = 0
    color_type: int = 0
    interlace: int = 0
    palette: bytes = b""
    transparency: bytes = b""
    idat: bytearray = field(default_factory=bytearray)


def decode_png(data: bytes) -> PngImage:
    if not data.startswith(_PNG_SIGNATURE):
        raise PngError("not a PNG file")
    chunks = _scan_chunks(data)
    _validate(chunks)
    channels = _COLOR_CHANNELS[chunks.color_type]
    raw = zlib.decompress(bytes(chunks.idat))
    pixels = _unfilter(raw, chunks.width, chunks.height, channels)
    return PngImage(
        chunks.width,
        chunks.height,
        chunks.bit_depth,
        chunks.color_type,
        bool(chunks.interlace),
        pixels,
        chunks.palette,
        chunks.transparency,
    )


def _scan_chunks(data: bytes) -> _PngChunks:
    chunks = _PngChunks()
    offset = 8
    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        kind = data[offset + 4 : offset + 8]
        body = data[offset + 8 : offset + 8 + length]
        if kind == b"IHDR":
            (
                chunks.width,
                chunks.height,
                chunks.bit_depth,
                chunks.color_type,
                _compression,
                _filter,
                chunks.interlace,
            ) = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            chunks.idat.extend(body)
        elif kind == b"PLTE":
            chunks.palette = body
        elif kind == b"tRNS":
            chunks.transparency = body
        elif kind == b"IEND":
            break
        offset += 12 + length
    return chunks


def _validate(chunks: _PngChunks) -> None:
    if chunks.width == 0 or chunks.height == 0:
        raise PngError("missing IHDR")
    if chunks.bit_depth != 8 or chunks.color_type not in _COLOR_CHANNELS:
        raise PngError(f"unsupported PNG variant (bit depth {chunks.bit_depth}, color type {chunks.color_type})")
    if chunks.interlace:
        raise PngError("interlaced PNG is not supported")


def _unfilter(raw: bytes, width: int, height: int, channels: int) -> bytes:
    stride = width * channels
    out = bytearray(height * stride)
    prior = bytearray(stride)
    position = 0
    for row in range(height):
        if position >= len(raw):
            raise PngError("truncated image data")
        filter_type = raw[position]
        position += 1
        line = bytearray(raw[position : position + stride])
        if len(line) < stride:
            raise PngError("truncated image data")
        position += stride
        _apply_filter(filter_type, line, bytes(prior), channels)
        out[row * stride : (row + 1) * stride] = line
        prior = line
    return bytes(out)


def _apply_filter(filter_type: int, line: bytearray, prior: bytes, channels: int) -> None:
    if filter_type == 0:
        return
    apply = _FILTERS.get(filter_type)
    if apply is None:
        raise PngError(f"unknown filter type {filter_type}")
    apply(line, prior, channels)


def _filter_sub(line: bytearray, prior: bytes, channels: int) -> None:
    for index in range(channels, len(line)):
        line[index] = (line[index] + line[index - channels]) & 0xFF


def _filter_up(line: bytearray, prior: bytes, channels: int) -> None:
    for index in range(len(line)):
        line[index] = (line[index] + prior[index]) & 0xFF


def _filter_average(line: bytearray, prior: bytes, channels: int) -> None:
    for index in range(len(line)):
        left = line[index - channels] if index >= channels else 0
        line[index] = (line[index] + ((left + prior[index]) >> 1)) & 0xFF


def _filter_paeth(line: bytearray, prior: bytes, channels: int) -> None:
    for index in range(len(line)):
        left = line[index - channels] if index >= channels else 0
        up_left = prior[index - channels] if index >= channels else 0
        line[index] = (line[index] + _paeth(left, prior[index], up_left)) & 0xFF


_FILTERS: dict[int, Callable[[bytearray, bytes, int], None]] = {
    1: _filter_sub,
    2: _filter_up,
    3: _filter_average,
    4: _filter_paeth,
}


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    distances = (abs(estimate - left), abs(estimate - up), abs(estimate - up_left))
    if distances[0] <= distances[1] and distances[0] <= distances[2]:
        return left
    if distances[1] <= distances[2]:
        return up
    return up_left


def alpha_at(image: PngImage, x: int, y: int) -> int:
    channels = _COLOR_CHANNELS[image.color_type]
    stride = image.width * channels
    base = y * stride + x * channels
    if image.color_type in (4, 6):
        return image.pixels[base + channels - 1]
    if image.color_type == 3:
        index = image.pixels[base]
        if index * 3 + 2 < len(image.palette) and index < len(image.transparency):
            return image.transparency[index]
        return 255
    return 255


def has_any_transparency(image: PngImage) -> bool:
    for y in range(image.height):
        for x in range(image.width):
            if alpha_at(image, x, y) < 255:
                return True
    return False


def central_content(image: PngImage) -> bool:
    x_start = image.width // 10
    x_end = image.width - x_start
    y_start = image.height // 10
    y_end = image.height - y_start
    for y in range(max(0, y_start), min(image.height, y_end)):
        for x in range(max(0, x_start), min(image.width, x_end)):
            if alpha_at(image, x, y) >= 128:
                return True
    return False


def path_of(relative: str) -> PurePosixPath:
    return PurePosixPath(relative)


__all__ = [
    "PngError",
    "PngImage",
    "central_content",
    "decode_png",
    "has_any_transparency",
    "path_of",
]
