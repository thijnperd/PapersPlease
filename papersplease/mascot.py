"""Police Little Pierre, the PapersPlease mascot, drawn in the terminal.

The picture comes from ``docs/mascot.png`` (with a packaged copy for installed
wheels). On a true-colour terminal it is drawn with half-block cells (``▀``/``▄``)
so the PNG shows at full detail at any width. Without colour it falls back to
shaded Unicode blocks, and ``PAPERSPLEASE_ASCII`` switches to pure ASCII.
"""

from __future__ import annotations

import os
import struct
import zlib
from functools import lru_cache
from io import TextIOBase

from . import ui

MASCOT_NAME = "Police Little Pierre"
HELP_COLUMNS = 26
LARGE_COLUMNS = 44
WELCOME_COLUMNS = 16

_HERE = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_PNG = os.path.join(_HERE, "mascot.png")
_DOCS_PNG = os.path.join(os.path.dirname(_HERE), "docs", "mascot.png")
_ALPHA_CUTOFF = 0.45
_ASCII_RAMP = " .:-=+*#%@"

Color = tuple[int, int, int]
Pixel = Color | None
Cell = tuple[Pixel, Pixel]


def _asset_bytes() -> bytes:
    for path in (_DOCS_PNG, _PACKAGE_PNG):
        try:
            with open(path, "rb") as handle:
                return handle.read()
        except OSError:
            continue
    return b""


def _decode_png(data: bytes) -> tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced PNG to RGBA bytes using only the stdlib."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        kind = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
        elif kind == b"IDAT":
            idat.extend(chunk)
        elif kind == b"IEND":
            break
    if bit_depth != 8 or interlace != 0 or color_type not in (0, 2, 4, 6):
        raise ValueError("unsupported PNG format")
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    stride = width * channels
    raw = zlib.decompress(bytes(idat))
    # Byte-wise addition mod 256 for the Up filter, done on the whole row as a
    # big integer: keep the low 7 bits of each byte apart so no carry leaks
    # into the next byte, then rebuild the top bit.
    low_mask = int.from_bytes(b"\x7f" * stride, "big")
    high_mask = int.from_bytes(b"\x80" * stride, "big")
    rows: list[bytes] = []
    prev = bytes(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        line = raw[offset : offset + stride]
        offset += stride
        if filter_type == 0:
            row = line
        elif filter_type == 1:
            buf = bytearray(line)
            if channels == 4:
                r, g, b, a = line[0], line[1], line[2], line[3]
                for x in range(4, stride, 4):
                    r = (r + line[x]) & 255
                    g = (g + line[x + 1]) & 255
                    b = (b + line[x + 2]) & 255
                    a = (a + line[x + 3]) & 255
                    buf[x] = r
                    buf[x + 1] = g
                    buf[x + 2] = b
                    buf[x + 3] = a
            else:
                for x in range(channels, stride):
                    buf[x] = (buf[x] + buf[x - channels]) & 255
            row = bytes(buf)
        elif filter_type == 2:
            above = int.from_bytes(prev, "big")
            delta = int.from_bytes(line, "big")
            total = (above & low_mask) + (delta & low_mask)
            row = ((total & low_mask) | ((above ^ delta ^ total) & high_mask)).to_bytes(stride, "big")
        elif filter_type == 3:
            buf = bytearray(line)
            for x in range(stride):
                left = buf[x - channels] if x >= channels else 0
                buf[x] = (buf[x] + ((left + prev[x]) >> 1)) & 255
            row = bytes(buf)
        elif filter_type == 4:
            buf = bytearray(line)
            for x in range(stride):
                left = buf[x - channels] if x >= channels else 0
                up = prev[x]
                upper_left = prev[x - channels] if x >= channels else 0
                estimate = left + up - upper_left
                da = abs(estimate - left)
                db = abs(estimate - up)
                dc = abs(estimate - upper_left)
                if da <= db and da <= dc:
                    predictor = left
                elif db <= dc:
                    predictor = up
                else:
                    predictor = upper_left
                buf[x] = (buf[x] + predictor) & 255
            row = bytes(buf)
        else:
            raise ValueError("bad PNG filter")
        rows.append(row)
        prev = row

    if color_type == 6:
        return width, height, b"".join(rows)
    rgba = bytearray(width * height * 4)
    out = 0
    for row in rows:
        if color_type == 2:
            for x in range(0, len(row), 3):
                rgba[out : out + 4] = row[x : x + 3] + b"\xff"
                out += 4
        elif color_type == 0:
            for x in range(len(row)):
                value = row[x]
                rgba[out : out + 4] = bytes((value, value, value, 255))
                out += 4
        else:  # color_type == 4
            for x in range(0, len(row), 2):
                value = row[x]
                rgba[out : out + 4] = bytes((value, value, value, row[x + 1]))
                out += 4
    return width, height, bytes(rgba)


@lru_cache(maxsize=1)
def _load_image() -> tuple[int, int, bytes] | None:
    data = _asset_bytes()
    if not data:
        return None
    try:
        return _decode_png(data)
    except (ValueError, struct.error, zlib.error):
        return None


@lru_cache(maxsize=16)
def _cells(columns: int) -> list[list[Cell]] | None:
    """Downsample the PNG to ``columns`` cells wide, with two pixels per cell."""
    image = _load_image()
    if image is None or columns < 1:
        return None
    width, height, rgba = image
    stride = width * 4
    source_rows = [rgba[y * stride : (y + 1) * stride] for y in range(height)]
    pixel_rows = max(2, round(columns * height / width))
    if pixel_rows % 2:
        pixel_rows += 1
    pixels: list[list[Pixel]] = []
    for ty in range(pixel_rows):
        y0 = (ty * height) // pixel_rows
        y1 = min(height, max(y0 + 1, ((ty + 1) * height) // pixel_rows))
        row: list[Pixel] = []
        for tx in range(columns):
            x0 = (tx * width) // columns
            x1 = min(width, max(x0 + 1, ((tx + 1) * width) // columns))
            red = green = blue = visible = 0
            for y in range(y0, y1):
                source = source_rows[y]
                alpha = source[x0 * 4 + 3 : x1 * 4 : 4]
                if not any(alpha):
                    continue
                reds = source[x0 * 4 : x1 * 4 : 4]
                greens = source[x0 * 4 + 1 : x1 * 4 : 4]
                blues = source[x0 * 4 + 2 : x1 * 4 : 4]
                for vr, vg, vb, va in zip(reds, greens, blues, alpha):
                    if va >= 128:
                        red += vr
                        green += vg
                        blue += vb
                        visible += 1
            area = (y1 - y0) * (x1 - x0)
            if area and visible / area >= _ALPHA_CUTOFF:
                row.append((red // visible, green // visible, blue // visible))
            else:
                row.append(None)
        pixels.append(row)
    occupied_rows = [i for i, row in enumerate(pixels) if any(pixel is not None for pixel in row)]
    if not occupied_rows:
        return []
    occupied_cols = [
        col
        for col in range(columns)
        if any(pixels[row][col] is not None for row in occupied_rows)
    ]
    pixels = [
        [pixels[row][col] for col in occupied_cols]
        for row in range(occupied_rows[0], occupied_rows[-1] + 1)
    ]
    if len(pixels) % 2:
        pixels.append([None] * len(occupied_cols))
    return [
        [(pixels[row][col], pixels[row + 1][col]) for col in range(len(occupied_cols))]
        for row in range(0, len(pixels), 2)
    ]


def _luminance(color: Color) -> float:
    return (299 * color[0] + 587 * color[1] + 114 * color[2]) / 255000.0


def _trim(row: list[Cell]) -> list[Cell]:
    end = len(row)
    while end > 0 and row[end - 1] == (None, None):
        end -= 1
    return row[:end]


def _render_truecolor(rows: list[list[Cell]]) -> str:
    lines: list[str] = []
    for row in rows:
        runs: list[tuple[str, Pixel, Pixel, int]] = []
        for top, bottom in _trim(row):
            if top is None and bottom is None:
                glyph, fg, bg = " ", None, None
            elif top is not None and bottom is None:
                glyph, fg, bg = "▀", top, None
            elif top is None and bottom is not None:
                glyph, fg, bg = "▄", bottom, None
            else:
                glyph, fg, bg = "▀", top, bottom
            if runs and runs[-1][0] == glyph and runs[-1][1] == fg and runs[-1][2] == bg:
                last = runs[-1]
                runs[-1] = (last[0], last[1], last[2], last[3] + 1)
            else:
                runs.append((glyph, fg, bg, 1))
        parts: list[str] = []
        for glyph, fg, bg, count in runs:
            if glyph == " ":
                parts.append(" " * count)
                continue
            fg_code = f"\x1b[38;2;{fg[0]};{fg[1]};{fg[2]}m" if fg else "\x1b[39m"
            bg_code = f"\x1b[48;2;{bg[0]};{bg[1]};{bg[2]}m" if bg else "\x1b[49m"
            parts.append(fg_code + bg_code + glyph * count)
        lines.append("".join(parts) + "\x1b[0m")
    return "\n".join(lines)


def _render_unicode_plain(rows: list[list[Cell]]) -> str:
    shades = "░▒▓█"
    lines: list[str] = []
    for row in rows:
        parts: list[str] = []
        for top, bottom in _trim(row):
            if top is None and bottom is None:
                parts.append(" ")
            elif top is not None and bottom is None:
                parts.append("▀")
            elif top is None and bottom is not None:
                parts.append("▄")
            else:
                bright = (_luminance(top) + _luminance(bottom)) / 2.0
                if bright >= 0.68:
                    parts.append(shades[3])
                elif bright >= 0.50:
                    parts.append(shades[2])
                elif bright >= 0.30:
                    parts.append(shades[1])
                else:
                    parts.append(shades[0])
        lines.append("".join(parts).rstrip())
    return "\n".join(lines)


def _render_ascii(rows: list[list[Cell]]) -> str:
    lines: list[str] = []
    for row in rows:
        parts: list[str] = []
        for top, bottom in _trim(row):
            visible = [color for color in (top, bottom) if color is not None]
            if not visible:
                parts.append(" ")
                continue
            coverage = len(visible) / 2.0
            bright = sum(_luminance(color) for color in visible) / len(visible)
            index = max(1, min(9, round(bright * coverage * 9)))
            parts.append(_ASCII_RAMP[index])
        lines.append("".join(parts).rstrip())
    return "\n".join(lines)


@lru_cache(maxsize=32)
def _render(columns: int, use_color: bool, use_unicode: bool) -> str:
    rows = _cells(columns)
    if rows is None:
        return ""
    if use_color and use_unicode:
        return _render_truecolor(rows)
    if use_unicode:
        return _render_unicode_plain(rows)
    return _render_ascii(rows)


def render_mascot(
    *,
    color: bool | None = None,
    stream: TextIOBase | None = None,
    unicode: bool | None = None,
    columns: int = HELP_COLUMNS,
    width: int | None = None,
) -> str:
    """Return Police Little Pierre from docs/mascot.png.

    ``width`` is the terminal width in columns; when it is narrower than
    ``columns``, the narrow-terminal fallback returns an empty string.
    """
    if columns < 1 or (width is not None and width < columns):
        return ""
    use_color = ui.color_enabled(stream) if color is None else color
    use_unicode = ui.unicode_enabled(stream) if unicode is None else unicode
    return _render(columns, bool(use_color) and bool(use_unicode), bool(use_unicode))
