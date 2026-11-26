#!/usr/bin/env python3
"""The World Today -- one poster summing up 26 November 2026.

This program is the make.fun entry for "Sum up 26 November's world
news in one image". It draws a single newspaper-style poster -- a
masthead naming Thursday 26 November 2026, six verified news stories
from that day, and a footer ticker -- and writes it as exactly one
PNG file, ``$MAKEFUN_OUTPUT_DIR/entry.png`` (``/output`` when the
variable is unset).

The six stories were verified against news reported on 26 November
2026 (Reuters world news summary, 26 Nov 2026; EUR Radio daily
briefing, 26 Nov 2026; The Hindu / Newsmriti headlines, 26 Nov 2026):

1. EGYPT -- at least 30 killed in a fuel tanker fire near Cairo.
2. TRADE -- the US proposes sweeping new tariffs on 14 partners.
3. UKRAINE -- Kyiv says it hit a Russian air base, five planes damaged.
4. SPACE -- BepiColombo reaches Mercury after an eight-year trip.
5. BANGLADESH -- garment workers win a 36% pay rise.
6. CULTURE -- Duran Duran guitarist Andy Taylor dies at 65.

Everything is drawn by this program alone: a built-in 5x7 bitmap
font for the letters and a hand-rolled PNG encoder (zlib + struct).
It uses only the Python 3 standard library, never touches the
network, and uses no licensed assets. All drawing is integer-only
with fixed text and fixed colours, so every run produces
byte-identical output.
"""

import binascii
import os
import struct
import sys
import unicodedata
import zlib

# ---------------------------------------------------------------------------
# The poster itself
# ---------------------------------------------------------------------------

MASTHEAD = "THE WORLD TODAY"
DATE_LINE = "THURSDAY 26 NOVEMBER 2026"

# (kicker, headline, summary) -- one row per story.
STORIES = [
    (
        "EGYPT",
        "AT LEAST 30 KILLED IN CAIRO FUEL TANKER FIRE",
        "A tanker carrying fuel overturned on a ring road near Cairo "
        "and burst into flames; 31 dead, 21 hurt.",
    ),
    (
        "TRADE",
        "US PROPOSES SWEEPING NEW TARIFFS ON 14 PARTNERS",
        "Washington says it will hit factory overcapacity abroad, "
        "with the highest rates aimed at China.",
    ),
    (
        "UKRAINE",
        "KYIV SAYS IT HIT RUSSIAN AIR BASE, FIVE PLANES DAMAGED",
        "Ukraine says its strike damaged five aircraft at a major "
        "Russian air base.",
    ),
    (
        "SPACE",
        "BEPICOLOMBO REACHES MERCURY AFTER EIGHT-YEAR TRIP",
        "The European-Japanese probe enters orbit around Mercury "
        "after an eight-year journey.",
    ),
    (
        "BANGLADESH",
        "GARMENT WORKERS WIN 36% PAY RISE",
        "Dhaka raises the minimum wage for entry-level garment "
        "workers by more than a third.",
    ),
    (
        "CULTURE",
        "DURAN DURAN GUITARIST ANDY TAYLOR DIES AT 65",
        "Taylor, guitarist and songwriter of the new-wave icons, "
        "dies aged 65.",
    ),
]

TICKER = "ALSO: MACY'S PARADE POSTPONED BY STORM - 20 HOSTAGES FREED IN COLOMBIA"

# ---------------------------------------------------------------------------
# Page geometry and palette
# ---------------------------------------------------------------------------

PAGE_W = 1024
PAGE_H = 1024
PAPER_RGB = (250, 244, 230)
INK_RGB = (32, 32, 32)
NAVY_RGB = (23, 42, 68)
GOLD_RGB = (198, 142, 40)
RED_RGB = (178, 60, 48)
FAINT_RGB = (122, 116, 108)
WHITE_RGB = (250, 248, 244)

MASTHEAD_H = 150
ROW_H = 138
MARGIN = 48
TEXT_W = PAGE_W - 2 * MARGIN
KICKER_SCALE = 2
HEADLINE_SCALE = 3
BODY_SCALE = 2
HEADLINE_STEP = 26
BODY_STEP = 18


def blank_page():
    """Return a fresh page: a list of bytearray rows, all paper colour."""
    row = bytearray(PAPER_RGB * PAGE_W)
    return [bytearray(row) for _ in range(PAGE_H)]


def set_pixel(page, x, y, colour):
    """Colour one pixel, silently ignoring out-of-bounds coordinates."""
    if 0 <= x < PAGE_W and 0 <= y < PAGE_H:
        row = page[y]
        row[x * 3] = colour[0]
        row[x * 3 + 1] = colour[1]
        row[x * 3 + 2] = colour[2]


def fill_rect(page, x0, y0, x1, y1, colour):
    """Paint the rectangle from (x0, y0) to (x1, y1) inclusive."""
    for y in range(max(0, y0), min(PAGE_H, y1 + 1)):
        row = page[y]
        for x in range(max(0, x0), min(PAGE_W, x1 + 1)):
            row[x * 3] = colour[0]
            row[x * 3 + 1] = colour[1]
            row[x * 3 + 2] = colour[2]


def draw_line(page, x0, y0, x1, y1, colour):
    """Paint a 1px line with Bresenham's algorithm."""
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        set_pixel(page, x, y, colour)
        if x == x1 and y == y1:
            return
        step = 2 * err
        if step >= dy:
            err += dy
            x += sx
        if step <= dx:
            err += dx
            y += sy


def fill_disc(page, cx, cy, radius, colour):
    """Paint a filled disc centred on (cx, cy)."""
    for y in range(cy - radius, cy + radius + 1):
        for x in range(cx - radius, cx + radius + 1):
            if (x - cx) * (x - cx) + (y - cy) * (y - cy) <= radius * radius:
                set_pixel(page, x, y, colour)


# ---------------------------------------------------------------------------
# 5x7 bitmap font ("1" = on, "0" = off)
# ---------------------------------------------------------------------------

GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    "c": ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    "d": ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    # "g" uses a closed lower loop (double-storey shape) so its
    # descender cannot be mistaken for the straight right tail of "q".
    "g": ("00000", "01110", "10001", "10001", "01111", "10001", "01110"),
    "h": ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "j": ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "p": ("00000", "00000", "11110", "10001", "10001", "11110", "10000"),
    "q": ("00000", "00000", "01111", "10001", "10001", "01111", "00001"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("01000", "01000", "11100", "01000", "01000", "01000", "00110"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10010", "01101"),
    "v": ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "w": ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    "x": ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    "y": ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    "z": ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
}


def measure_text(text, scale):
    """Width in pixels of `text` drawn at `scale` (one blank column gap)."""
    if not text:
        return 0
    return len(text) * (5 * scale + scale) - scale


def typeset(page, text, x, y, scale, colour):
    """Draw `text` with its top-left corner at (x, y)."""
    for index, ch in enumerate(text):
        glyph = GLYPHS.get(ch)
        if glyph is None:
            raise ValueError("no glyph for character %r" % ch)
        cx = x + index * (5 * scale + scale)
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "1":
                    fill_rect(
                        page,
                        cx + col * scale,
                        y + row * scale,
                        cx + col * scale + scale - 1,
                        y + row * scale + scale - 1,
                        colour,
                    )


def wrap_words(text, scale, max_width):
    """Greedy word wrap of `text` to lines fitting `max_width` pixels.

    Words are never split: a single word longer than the line is left
    whole on its own line, and the caller checks the result fits.
    """
    max_chars = max_width // (6 * scale)
    if max_chars < 1:
        raise ValueError("wrap width too small for scale %d" % scale)
    lines = []
    current = ""
    for word in text.split(" "):
        if not current:
            candidate = word
        else:
            candidate = current + " " + word
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


# ---------------------------------------------------------------------------
# Poster composition, one part at a time
# ---------------------------------------------------------------------------

def draw_masthead(page):
    """Paint the navy masthead band, title, date line and globe motif."""
    fill_rect(page, 0, 0, PAGE_W - 1, MASTHEAD_H - 1, NAVY_RGB)
    fill_rect(page, 0, MASTHEAD_H - 1, PAGE_W - 1, MASTHEAD_H - 1, GOLD_RGB)
    fill_rect(page, 0, MASTHEAD_H, PAGE_W - 1, MASTHEAD_H + 2, GOLD_RGB)
    # Small globe at the left of the masthead.
    fill_disc(page, 104, 72, 34, GOLD_RGB)
    fill_disc(page, 104, 72, 30, NAVY_RGB)
    draw_line(page, 104, 42, 104, 102, GOLD_RGB)
    draw_line(page, 74, 72, 134, 72, GOLD_RGB)
    draw_line(page, 78, 52, 130, 92, GOLD_RGB)
    draw_line(page, 130, 52, 78, 92, GOLD_RGB)
    title_x = (PAGE_W - measure_text(MASTHEAD, 5)) // 2
    typeset(page, MASTHEAD, title_x, 28, 5, WHITE_RGB)
    date_x = (PAGE_W - measure_text(DATE_LINE, 3)) // 2
    typeset(page, DATE_LINE, date_x, 96, 3, GOLD_RGB)


def draw_story(page, index, kicker, headline, summary):
    """Paint one story row: kicker, wrapped headline, wrapped summary."""
    y0 = MASTHEAD_H + 6 + index * ROW_H
    fill_rect(page, MARGIN, y0 + 8, MARGIN + 10, y0 + 18, RED_RGB)
    typeset(page, kicker, MARGIN + 20, y0 + 6, KICKER_SCALE, RED_RGB)
    head_lines = wrap_words(headline, HEADLINE_SCALE, TEXT_W)
    y = y0 + 28
    for line in head_lines:
        typeset(page, line, MARGIN, y, HEADLINE_SCALE, INK_RGB)
        y += HEADLINE_STEP
    body_lines = wrap_words(summary, BODY_SCALE, TEXT_W)
    y += 4
    for line in body_lines:
        typeset(page, line, MARGIN, y, BODY_SCALE, FAINT_RGB)
        y += BODY_STEP
    if index < len(STORIES) - 1:
        draw_line(page, MARGIN, y0 + ROW_H - 8, PAGE_W - MARGIN,
                  y0 + ROW_H - 8, FAINT_RGB)


def draw_ticker(page):
    """Paint the footer ticker strip with two extra items."""
    y0 = MASTHEAD_H + 6 + len(STORIES) * ROW_H
    fill_rect(page, 0, y0, PAGE_W - 1, PAGE_H - 1, NAVY_RGB)
    ticker_x = (PAGE_W - measure_text(TICKER, BODY_SCALE)) // 2
    typeset(page, TICKER, ticker_x, y0 + 12, BODY_SCALE, WHITE_RGB)


def assemble_poster(page):
    """Draw every part of the poster onto the page, in order."""
    draw_masthead(page)
    for index, (kicker, headline, summary) in enumerate(STORIES):
        draw_story(page, index, kicker, headline, summary)
    draw_ticker(page)


# ---------------------------------------------------------------------------
# PNG encoding (truecolour, filter 0, zlib level 9)
# ---------------------------------------------------------------------------

def png_chunk(kind, payload):
    """One PNG chunk: length, type, data, CRC."""
    head = kind + payload
    return struct.pack(">I", len(payload)) + head + struct.pack(
        ">I", binascii.crc32(head) & 0xFFFFFFFF
    )


def render_png(page):
    """Encode the page as PNG bytes (no timestamps, fully deterministic)."""
    ihdr = struct.pack(">IIBBBBB", PAGE_W, PAGE_H, 8, 2, 0, 0, 0)
    raw = bytearray()
    for row in page:
        raw.append(0)  # filter type 0: none
        raw += row
    idat = zlib.compress(bytes(raw), 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", idat)
        + png_chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Validation + publishing
# ---------------------------------------------------------------------------

def reject_hidden_chars(line):
    """Reject invisible/control characters in one poster line."""
    for ch in line:
        code = ord(ch)
        if code < 0x20 or 0x7F <= code < 0xA0:
            raise ValueError("poster line must not contain control characters")
        if code in (0xFEFF, 0x2028, 0x2029):
            raise ValueError("poster line must not contain BOM or separators")
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError("poster line must not contain surrogates")
        if unicodedata.category(ch) in ("Cf", "Zl", "Zp"):
            raise ValueError("poster line must not contain invisible format chars")
    line.encode("utf-8")  # must be valid UTF-8


def validate_text_lines():
    """Reject hidden characters in every line the poster will draw."""
    reject_hidden_chars(MASTHEAD)
    reject_hidden_chars(DATE_LINE)
    reject_hidden_chars(TICKER)
    for kicker, headline, summary in STORIES:
        reject_hidden_chars(kicker)
        reject_hidden_chars(headline)
        reject_hidden_chars(summary)


def validate_layout():
    """Check the wrapped text fits the page before drawing anything."""
    if measure_text(TICKER, BODY_SCALE) > TEXT_W:
        raise ValueError("ticker too wide for the page")
    for _kicker, headline, summary in STORIES:
        if len(wrap_words(headline, HEADLINE_SCALE, TEXT_W)) > 2:
            raise ValueError("headline wraps to more than 2 lines: %r" % headline)
        if len(wrap_words(summary, BODY_SCALE, TEXT_W)) > 2:
            raise ValueError("summary wraps to more than 2 lines: %r" % summary)


def validate_poster():
    """Validate poster text and layout before drawing anything."""
    validate_text_lines()
    validate_layout()


def validate_png(data):
    """Validate the encoded PNG against the competition gate."""
    if len(data) > 1048576:
        raise ValueError("PNG larger than 1 MiB: %d bytes" % len(data))
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("missing PNG signature")
    width, height = struct.unpack(">II", data[16:24])
    if (width, height) != (PAGE_W, PAGE_H):
        raise ValueError("unexpected PNG size %dx%d" % (width, height))
    if width > 1024 or height > 1024:
        raise ValueError("PNG larger than 1024x1024")


def drain_fd(fd, data):
    """Push every byte into fd; a single os.write may fall short."""
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        if written == 0:
            raise OSError("os.write wrote 0 bytes")
        view = view[written:]


def create_staging_file(out_dir):
    """Create an exclusive staging file in the output dir and return it."""
    for attempt in range(100):
        suffix = "" if attempt == 0 else ".%d" % attempt
        staging = os.path.join(
            out_dir, ".entry.png.tmp.%d%s" % (os.getpid(), suffix)
        )
        try:
            fd = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        return staging, fd
    raise OSError("could not create a unique staging file in %r" % out_dir)


def clear_output_dir(out_dir, keep):
    """Delete stale entries from the output dir, keeping only `keep`.

    The directory itself is never deleted; empty subdirectories are
    removed, non-empty ones are left alone.
    """
    for name in os.listdir(out_dir):
        if name == keep:
            continue
        path = os.path.join(out_dir, name)
        try:
            if os.path.islink(path) or os.path.isfile(path):
                os.unlink(path)
            elif os.path.isdir(path):
                try:
                    os.rmdir(path)
                except OSError:
                    pass
        except OSError:
            pass


def publish_png(out_dir, target, data):
    """Write `data` to a staging file, then atomically rename it over target."""
    staging, fd = create_staging_file(out_dir)
    try:
        drain_fd(fd, data)
        os.fsync(fd)
    except BaseException:
        # A failed write must not leave a staging file behind.
        try:
            os.close(fd)
        finally:
            try:
                os.unlink(staging)
            except OSError:
                pass
        raise
    os.close(fd)
    os.chmod(staging, 0o644)
    dir_fd = os.open(out_dir, os.O_RDONLY)
    try:
        os.replace(staging, target)
        os.fsync(dir_fd)
    except BaseException:
        # The rename failed, so the staging file is still ours to clean.
        try:
            os.unlink(staging)
        except OSError:
            pass
        raise
    finally:
        os.close(dir_fd)


def main():
    validate_poster()
    page = blank_page()
    assemble_poster(page)
    data = render_png(page)
    validate_png(data)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, "entry.png")
    clear_output_dir(out_dir, "entry.png")
    publish_png(out_dir, target, data)
    # Read the file back and compare bytes: the rename must have landed
    # exactly what we staged, with no truncation or corruption.
    with open(target, "rb") as handle:
        roundtrip = handle.read()
    if roundtrip != data:
        raise SystemExit("read-back mismatch: entry.png differs from PNG bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
