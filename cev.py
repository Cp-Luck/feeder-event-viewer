"""Read and check a raw CEV event file from an SEL relay.

A CEV file is a text file. The first lines describe the event, then there is
one line per sample, then the relay settings as one long text block.
Every line ends with a checksum, so a damaged file can be detected.
"""
import csv
import io
import re
from dataclasses import dataclass
from datetime import datetime

import numpy as np

POWER_FREQUENCY_HZ = 60
CURRENT_CHANNELS = ["IA", "IB", "IC", "IG"]


class CevError(Exception):
    """The file cannot be read. The message is written for the user."""


@dataclass
class CevEvent:
    relay_model: str
    trigger_time: datetime          # relay clock, time of the trigger row
    event_type: str                 # as reported by the relay, for example BG
    samples_per_cycle: int
    trigger_index: int              # counted from 0
    time_ms: np.ndarray             # 0 at the trigger row
    currents: dict[str, np.ndarray]  # stored samples, before any scaling
    bits: dict[str, np.ndarray]     # relay bit name -> array of 0 and 1
    settings_text: str
    bad_checksum_lines: list[int]   # line numbers, counted from 1

    @property
    def sample_count(self):
        return len(self.time_ms)

    @property
    def trigger_row(self):
        """Trigger row counted from 1, the way a person counts rows."""
        return self.trigger_index + 1


def read_cev(data: bytes) -> CevEvent:
    text = data.decode("latin-1")
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline="")) if row]
    except csv.Error:
        rows = []
    if len(rows) < 8 or not rows[1][0].startswith("FID="):
        raise CevError("This is not a CEV relay event file. Line 2 should start with FID=.")

    names = rows[6]
    if "TRIG" not in names or any(c not in names for c in CURRENT_CHANNELS):
        raise CevError("Line 7 of the CEV file does not name the columns IA, IB, IC, IG and TRIG.")

    samples = []
    for row in rows[7:]:
        if row[0] == "SETTINGS":
            break
        samples.append(row)

    trigger_time, event_type, samples_per_cycle = _read_event_header(rows)
    if len(samples) < samples_per_cycle:
        raise CevError("The CEV file holds less than one cycle of samples.")
    for number, row in enumerate(samples, start=1):
        if len(row) != len(names):
            raise CevError(f"Sample {number} in the CEV file has {len(row)} fields, "
                           f"but line 7 names {len(names)}. The file may be cut off.")

    trigger_column = names.index("TRIG")
    trigger_index = next((i for i, row in enumerate(samples) if ">" in row[trigger_column]), None)
    if trigger_index is None:
        raise CevError("The CEV file has no trigger row. No row has > in the TRIG column.")

    ms_per_sample = 1000 / (samples_per_cycle * POWER_FREQUENCY_HZ)
    return CevEvent(
        relay_model=_relay_model(rows[1][0]),
        trigger_time=trigger_time,
        event_type=event_type,
        samples_per_cycle=samples_per_cycle,
        trigger_index=trigger_index,
        time_ms=(np.arange(len(samples)) - trigger_index) * ms_per_sample,
        currents={c: _read_currents(samples, names.index(c), c) for c in CURRENT_CHANNELS},
        bits=_read_bits(samples, names[-2].split()),
        settings_text=_settings_text(text),
        bad_checksum_lines=find_bad_checksums(data),
    )


def _relay_model(fid):
    """'FID=SEL-351A-R000-V0-...' gives 'SEL-351A'."""
    match = re.match(r"FID=(SEL-[^-]+)", fid)
    return match.group(1) if match else fid.removeprefix("FID=")


def _read_event_header(rows):
    try:
        month, day, year, hour, minute, second, ms = (int(v) for v in rows[3][:7])
        trigger_time = datetime(year, month, day, hour, minute, second, ms * 1000)
    except ValueError:
        raise CevError("Line 4 of the CEV file does not hold a valid date and time.") from None
    try:
        samples_per_cycle = int(rows[5][1])
        event_type = rows[5][4].strip()
    except (ValueError, IndexError):
        raise CevError("Line 6 of the CEV file does not hold the samples per cycle "
                       "and event type.") from None
    if samples_per_cycle < 4:
        raise CevError(f"Line 6 of the CEV file gives {samples_per_cycle} samples per cycle. "
                       "At least 4 are needed.")
    return trigger_time, event_type, samples_per_cycle


def _read_currents(samples, column, name):
    try:
        return np.array([float(row[column]) for row in samples])
    except ValueError:
        raise CevError(f"Column {name} in the CEV file has a value that is not a number.") from None


def _read_bits(samples, bit_names):
    """Unpack the hex text of each row into one 0/1 array per relay bit."""
    unpacked = []
    for number, row in enumerate(samples, start=1):
        try:
            binary = f"{int(row[-2], 16):b}".zfill(len(bit_names))
        except ValueError:
            raise CevError(f"Sample {number} in the CEV file has relay bits "
                           "that are not hexadecimal.") from None
        if len(binary) != len(bit_names):
            raise CevError("The CEV file has more relay bits than bit names in line 7.")
        unpacked.append([int(b) for b in binary])
    table = np.array(unpacked)
    # The leftmost bit belongs to the first name. A * marks an unused bit.
    return {name: table[:, i] for i, name in enumerate(bit_names) if name != "*"}


def find_bad_checksums(data: bytes) -> list[int]:
    """Return the line number of every line whose checksum is wrong.

    The checksum is the sum of all character codes before the opening quote of
    the last field, kept to 16 bits. The settings block spans many text lines
    but has a single checksum, so it is checked as one piece.
    """
    header, marker, tail = data.partition(b'"SETTINGS"')
    pieces = header.splitlines()
    if marker:
        settings_line, _, block = (marker + tail).partition(b"\n")
        pieces += [settings_line.rstrip(b"\r"), block.rstrip()]
    return [number for number, piece in enumerate(pieces, start=1)
            if piece.strip() and not _checksum_ok(piece)]


def _checksum_ok(line: bytes) -> bool:
    match = re.search(rb'"([0-9A-Fa-f]{4})"$', line)
    if not match:
        return False
    return sum(line[:match.start()]) & 0xFFFF == int(match.group(1), 16)


def _settings_text(text):
    _, marker, tail = text.partition('"SETTINGS"')
    if not marker:
        return ""
    block = tail.partition("\n")[2].strip()
    return block[1:block.rfind('","')].replace("\r\n", "\n")


# Label, possible names in the relay (SEL-351A name first, then SEL-751), is it a pickup in amps?
SETTINGS = [
    ("CT ratio", ["CTR"], False),
    ("Phase time-overcurrent pickup", ["51PP", "51P1P"], True),
    ("Phase curve", ["51PC", "51P1C"], False),
    ("Phase time dial", ["51PTD", "51P1TD"], False),
    ("Ground time-overcurrent pickup", ["51GP", "51G1P"], True),
    ("Ground curve", ["51GC", "51G1C"], False),
    ("Ground time dial", ["51GTD", "51G1TD"], False),
    ("Phase instantaneous", ["50P1P"], True),
    ("Ground instantaneous", ["50G1P"], True),
    ("Reclosing shots", ["E79"], False),
    ("Trip equation", ["TR"], False),
]


def find_setting(settings_text, name):
    """Return the value of `NAME = value`, or None. TR is read to the end of its line."""
    value = r"([^\n]*\S)" if name == "TR" else r"(\S+)"
    match = re.search(rf"(?<!\S){re.escape(name)}[ \t]*=[ \t]*{value}", settings_text)
    return match.group(1) if match else None


def settings_table(settings_text):
    """Rows of (label, name in relay, value, primary amps) for the screen."""
    ct_ratio = _to_float(find_setting(settings_text, "CTR"))
    rows = []
    for label, names, is_pickup in SETTINGS:
        name, value = names[0], None
        for candidate in names:
            value = find_setting(settings_text, candidate)
            if value is not None:
                name = candidate
                break
        # A pickup is set in secondary amps. Times the CT ratio gives line amps.
        amps = _to_float(value) if is_pickup else None
        primary = f"{amps * ct_ratio:,.0f} A" if amps is not None and ct_ratio else ""
        rows.append((label, name, value or "Not found", primary))
    return rows


def _to_float(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None
