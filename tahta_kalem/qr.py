"""Pure-Python QR Code encoder (ISO/IEC 18004 Byte mode, Versions 1..6, ECC-L).

Zero external dependencies — generates crisp QPixmap QR codes for LAN board sharing.
"""

from __future__ import annotations

from typing import List, Tuple

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap

# (version, total_codewords, ec_codewords_per_block, align_centers)
# Single-block ECC-L tables for Versions 1..6 (handles up to 134 UTF-8 bytes)
_VER_SPEC: List[Tuple[int, int, int, Tuple[int, ...]]] = [
    (1, 26, 7, ()),
    (2, 44, 10, (6, 18)),
    (3, 70, 15, (6, 22)),
    (4, 100, 20, (6, 26)),
    (5, 134, 26, (6, 30)),
    (6, 172, 18, (6, 34)),  # V6-L uses 2 blocks of (68 data + 18 ec)
]

# GF(256) with primitive polynomial 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_encode(data: List[int], ec_len: int) -> List[int]:
    gen = [1]
    for i in range(ec_len):
        nxt = [0] * (len(gen) + 1)
        root = _EXP[i]
        for j, coeff in enumerate(gen):
            nxt[j] ^= coeff
            nxt[j + 1] ^= _gf_mul(coeff, root)
        gen = nxt
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        factor = rem[i]
        if factor != 0:
            for j in range(1, len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], factor)
    return rem[len(data) :]


def _format_bits(mask: int) -> int:
    # ECC-L = 01
    data = (0b01 << 3) | mask
    rem = data << 10
    for i in range(14, 9, -1):
        if rem & (1 << i):
            rem ^= 0x537 << (i - 10)
    return ((data << 10) | rem) ^ 0x5412


def encode_qr_matrix(text: str) -> List[List[bool]]:
    """Encode UTF-8 string into a square boolean QR matrix (True = dark module)."""
    payload = text.encode("utf-8")
    ver = 0
    total_cw = 0
    ec_cw = 0
    align: Tuple[int, ...] = ()
    for v, tot, ec, al in _VER_SPEC:
        blocks = 2 if v == 6 else 1
        data_cap = tot - ec * blocks
        # 4-bit mode + 8-bit length + payload bytes
        if len(payload) + 2 <= data_cap:
            ver, total_cw, ec_cw, align = v, tot, ec, al
            break
    if ver == 0:
        raise ValueError(f"QR payload too long ({len(payload)} bytes; max 134)")

    blocks = 2 if ver == 6 else 1
    data_cap = total_cw - ec_cw * blocks

    # Build bit stream: Byte mode (0100), 8-bit length, payload, terminator, pad bytes
    bits: List[int] = []

    def push(val: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push(0b0100, 4)
    push(len(payload), 8)
    for b in payload:
        push(b, 8)
    push(0, min(4, data_cap * 8 - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)
    codewords = [
        sum(bits[i + k] << (7 - k) for k in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_seq = (0xEC, 0x11)
    pi = 0
    while len(codewords) < data_cap:
        codewords.append(pad_seq[pi & 1])
        pi += 1

    # Reed-Solomon blocks & interleaving
    if blocks == 1:
        stream = codewords + _rs_encode(codewords, ec_cw)
    else:
        half = data_cap // 2
        b1, b2 = codewords[:half], codewords[half:]
        e1, e2 = _rs_encode(b1, ec_cw), _rs_encode(b2, ec_cw)
        stream = []
        for i in range(half):
            stream.append(b1[i])
            stream.append(b2[i])
        for i in range(ec_cw):
            stream.append(e1[i])
            stream.append(e2[i])

    size = 17 + 4 * ver
    grid: List[List[bool]] = [[False] * size for _ in range(size)]
    reserved: List[List[bool]] = [[False] * size for _ in range(size)]

    def set_fn(r: int, c: int, val: bool) -> None:
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            reserved[r][c] = True

    # Finder patterns + separators
    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_core = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_fn(r, c, in_outer and (on_border or in_core))

    # Alignment patterns
    for ar in align:
        for ac in align:
            if reserved[ar][ac]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    set_fn(ar + dr, ac + dc, max(abs(dr), abs(dc)) != 1)

    # Timing patterns & dark module
    for i in range(8, size - 8):
        set_fn(6, i, i % 2 == 0)
        set_fn(i, 6, i % 2 == 0)
    set_fn(size - 8, 8, True)

    # Reserve format info cells
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    # Place data bits in upward/downward 2-column zig-zag
    stream_bits = [(cw >> s) & 1 for cw in stream for s in range(7, -1, -1)]
    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for c in (col, col - 1):
                if not reserved[r][c]:
                    grid[r][c] = bool(stream_bits[bit_idx]) if bit_idx < len(stream_bits) else False
                    bit_idx += 1
        col -= 2
        upward = not upward

    # Pick lowest-penalty mask among all 8 standard masks
    mask_fns = [
        lambda r, c: (r + c) % 2 == 0,
        lambda r, c: r % 2 == 0,
        lambda r, c: c % 3 == 0,
        lambda r, c: (r + c) % 3 == 0,
        lambda r, c: (r // 2 + c // 3) % 2 == 0,
        lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
        lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
        lambda r, c: ((r + c) % 2 + (r * c) % 3) % 2 == 0,
    ]

    best_mat = grid
    best_score = 10**9
    for m_idx, mfn in enumerate(mask_fns):
        cand = [
            [
                (not grid[r][c]) if (not reserved[r][c] and mfn(r, c)) else grid[r][c]
                for c in range(size)
            ]
            for r in range(size)
        ]
        # Apply format bits
        fmt = _format_bits(m_idx)
        for i in range(6):
            cand[8][i] = bool((fmt >> (14 - i)) & 1)
        cand[8][7] = bool((fmt >> 8) & 1)
        cand[8][8] = bool((fmt >> 7) & 1)
        cand[7][8] = bool((fmt >> 6) & 1)
        for i in range(6):
            cand[5 - i][8] = bool((fmt >> (5 - i)) & 1)
        for i in range(8):
            cand[8][size - 1 - i] = bool((fmt >> i) & 1)
        for i in range(7):
            cand[size - 1 - i][8] = bool((fmt >> (14 - i)) & 1)

        # Simple penalty: balance + 2x2 blocks
        dark = sum(1 for row in cand for v in row if v)
        score = abs(dark * 100 // (size * size) - 50) * 10
        for r in range(size - 1):
            for c in range(size - 1):
                if cand[r][c] == cand[r][c + 1] == cand[r + 1][c] == cand[r + 1][c + 1]:
                    score += 3
        if score < best_score:
            best_score = score
            best_mat = cand

    return best_mat


def render_qr_pixmap(text: str, pixel_size: int = 220, quiet_zone: int = 4) -> QPixmap:
    """Render a crisp QR code QPixmap with white quiet zone."""
    mat = encode_qr_matrix(text)
    n = len(mat)
    total = n + quiet_zone * 2
    scale = max(2, pixel_size // total)
    dim = total * scale

    img = QImage(dim, dim, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    p = QPainter(img)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0F172A"))
    for r, row in enumerate(mat):
        for c, dark in enumerate(row):
            if dark:
                p.drawRect((c + quiet_zone) * scale, (r + quiet_zone) * scale, scale, scale)
    p.end()
    return QPixmap.fromImage(img)
