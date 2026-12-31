"""Pure-Python QR code matrix generator and encrypted identity backup helpers."""

from __future__ import annotations

import base64
import json
import os
from typing import Any

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# --- Minimal QR Code Encoder (Byte Mode, ECC Level L, Versions 1..6) ---
_EC_L_SPECS = [
    # (version, total_codewords, ec_per_block, num_blocks, max_bytes)
    (1, 26, 7, 1, 17),
    (2, 44, 10, 1, 32),
    (3, 70, 15, 1, 53),
    (4, 100, 20, 1, 78),
    (5, 134, 26, 1, 106),
    (6, 172, 18, 2, 134),
]

_ALIGNMENT_POSITIONS: dict[int, list[int]] = {
    1: [],
    2: [6, 18],
    3: [6, 22],
    4: [6, 26],
    5: [6, 30],
    6: [6, 34],
}

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_gen_poly(degree: int) -> list[int]:
    g = [1]
    for i in range(degree):
        ng = [0] * (len(g) + 1)
        for j, coef in enumerate(g):
            ng[j] ^= coef
            ng[j + 1] ^= _gf_mul(coef, _GF_EXP[i])
        g = ng
    return g


def _rs_remainder(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_gen_poly(ec_len)
    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data) :]


def _format_bits_l(mask: int) -> int:
    data = (0b01 << 3) | mask  # ECC L = 01
    rem = data << 10
    gen = 0x537
    for i in range(4, -1, -1):
        if (rem >> (i + 10)) & 1:
            rem ^= gen << i
    return ((data << 10) | rem) ^ 0x5412


def generate_qr_matrix(text: str) -> list[list[int]]:
    """Encode short UTF-8 text (e.g. lxmf://...) into a 2D QR module matrix (0/1)."""
    payload = text.encode("utf-8")
    spec = None
    for s in _EC_L_SPECS:
        if len(payload) <= s[4]:
            spec = s
            break
    if spec is None:
        raise ValueError("Text too long for QR encoder.")

    version, total_cw, ec_cw, num_blocks, _ = spec
    data_cw_total = total_cw - ec_cw * num_blocks

    # Bit stream: Byte mode (0100), 8-bit length, payload, terminator, pad
    bits: list[int] = [0, 1, 0, 0]
    for b in range(7, -1, -1):
        bits.append((len(payload) >> b) & 1)
    for byte in payload:
        for b in range(7, -1, -1):
            bits.append((byte >> b) & 1)
    for _ in range(min(4, data_cw_total * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_bytes = [
        sum(bits[i + j] << (7 - j) for j in range(8))
        for i in range(0, len(bits), 8)
    ]
    pad_cycle = [0xEC, 0x11]
    while len(data_bytes) < data_cw_total:
        data_bytes.append(pad_cycle[(len(data_bytes) - len(bits) // 8) % 2])

    # Split into blocks and compute Reed-Solomon ECC
    block_size = data_cw_total // num_blocks
    blocks = [
        data_bytes[i * block_size : (i + 1) * block_size]
        for i in range(num_blocks)
    ]
    ec_blocks = [_rs_remainder(b, ec_cw) for b in blocks]

    interleaved: list[int] = []
    for i in range(block_size):
        for b in blocks:
            interleaved.append(b[i])
    for i in range(ec_cw):
        for eb in ec_blocks:
            interleaved.append(eb[i])

    size = version * 4 + 17
    grid = [[-1] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_mod(r: int, c: int, val: int, lock: bool = True) -> None:
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            if lock:
                reserved[r][c] = True

    def add_finder(r0: int, c0: int) -> None:
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < size and 0 <= cc < size:
                    in_outer = 0 <= r <= 6 and 0 <= c <= 6
                    val = 1 if (
                        in_outer
                        and (
                            r in (0, 6)
                            or c in (0, 6)
                            or (2 <= r <= 4 and 2 <= c <= 4)
                        )
                    ) else 0
                    set_mod(rr, cc, val, True)

    add_finder(0, 0)
    add_finder(0, size - 7)
    add_finder(size - 7, 0)

    # Alignment patterns
    align = _ALIGNMENT_POSITIONS[version]
    for r in align:
        for c in align:
            if reserved[r][c]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                    set_mod(r + dr, c + dc, val, True)

    # Timing patterns & dark module
    for i in range(8, size - 8):
        if not reserved[6][i]:
            set_mod(6, i, 1 if i % 2 == 0 else 0, True)
        if not reserved[i][6]:
            set_mod(i, 6, 1 if i % 2 == 0 else 0, True)
    set_mod(size - 8, 8, 1, True)

    # Reserve format info cells
    for i in range(9):
        if not reserved[8][i]:
            reserved[8][i] = True
        if not reserved[i][8]:
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    # Place data bits (mask 0: (r + c) % 2 == 0)
    bit_stream = [
        (byte >> b) & 1 for byte in interleaved for b in range(7, -1, -1)
    ]
    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for c in (col, col - 1):
                if not reserved[row][c]:
                    bit = bit_stream[bit_idx] if bit_idx < len(bit_stream) else 0
                    bit_idx += 1
                    if (row + c) % 2 == 0:
                        bit ^= 1
                    grid[row][c] = bit
        col -= 2
        upward = not upward

    # Write format info for mask 0
    fmt = _format_bits_l(0)
    for i in range(6):
        grid[8][i] = (fmt >> (14 - i)) & 1
    grid[8][7] = (fmt >> 8) & 1
    grid[8][8] = (fmt >> 7) & 1
    grid[7][8] = (fmt >> 6) & 1
    for i in range(6):
        grid[5 - i][8] = (fmt >> (5 - i)) & 1
    for i in range(7):
        grid[size - 1 - i][8] = (fmt >> (14 - i)) & 1
    for i in range(8):
        grid[8][size - 8 + i] = (fmt >> (7 - i)) & 1

    return [[1 if cell == 1 else 0 for cell in row] for row in grid]


# --- Encrypted Identity Backup Helpers ---
def _derive_fernet_key(passphrase: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=390000,
    )
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode("utf-8")))


def encrypt_identity_backup(raw_identity: bytes, passphrase: str, address: str) -> str:
    """Encrypt raw RNS.Identity bytes with a passphrase into a portable JSON string."""
    if not passphrase:
        raise ValueError("Passphrase cannot be empty.")
    salt = os.urandom(16)
    token = Fernet(_derive_fernet_key(passphrase, salt)).encrypt(raw_identity)
    payload: dict[str, Any] = {
        "format": "lattice-identity-v1",
        "address": address,
        "salt": base64.b64encode(salt).decode("ascii"),
        "token": token.decode("ascii"),
    }
    return json.dumps(payload, indent=2)


def decrypt_identity_backup(backup_text: str, passphrase: str) -> bytes:
    """Decrypt a portable JSON identity backup back into raw RNS.Identity bytes."""
    if not passphrase:
        raise ValueError("Passphrase cannot be empty.")
    data = json.loads(backup_text)
    if data.get("format") != "lattice-identity-v1":
        raise ValueError("Unsupported identity backup format.")
    salt = base64.b64decode(data["salt"])
    token = data["token"].encode("ascii")
    return Fernet(_derive_fernet_key(passphrase, salt)).decrypt(token)
