import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def sample_bytes():
    return (ROOT / "sample_data" / "feeder_1201_sample_RAW.CEV").read_bytes()


@pytest.fixture
def no_trip_bytes(sample_bytes):
    """The sample with TRIP cleared in every row and each checksum corrected."""
    lines = sample_bytes.split(b"\r\n")
    names = lines[6].split(b'"')[-4].split()
    trip_from_right = len(names) - 1 - names.index(b"TRIP")
    for i in range(7, lines.index(b'"SETTINGS","02E1"')):
        before, old_hex, _, _, _ = lines[i].rsplit(b'"', 4)
        bits = int(old_hex, 16) & ~(1 << trip_from_right)
        body = before + b'"' + f"{bits:0{len(old_hex)}X}".encode() + b'",'
        lines[i] = body + f'"{sum(body) & 0xFFFF:04X}"'.encode()
    return b"\r\n".join(lines)
