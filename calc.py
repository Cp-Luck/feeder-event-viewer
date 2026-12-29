"""Current and timing calculations. No screen code and no file reading here.

Scaling: these CEV files store samples so that the PEAK of a sine wave equals
its RMS value. A 100 A RMS sine is stored with a peak of 100, not 141. That is
why sqrt(2) shows up in places where a textbook formula would not have it.
"""
from dataclasses import dataclass

import numpy as np

PICKUP_BITS = ["51P", "51G", "50P1", "50G1"]
SHOWN_BITS = PICKUP_BITS + ["TRIP", "52A"]
PHASES = ["IA", "IB", "IC"]


def waveform(x):
    """Actual instantaneous current in amps."""
    return np.asarray(x) * np.sqrt(2)


def one_cycle_rms(x, n):
    """RMS of the latest n samples. Includes DC offset and harmonics."""
    windows = np.lib.stride_tricks.sliding_window_view(np.asarray(x, float), n)
    return _align(np.sqrt(2) * np.sqrt(np.sum(windows**2, axis=1) / n), n)


def fundamental_rms(x, n):
    """60 Hz part only, from a one-cycle Fourier filter.

    Multiplying by a 60 Hz rotating vector and summing over exactly one cycle
    cancels a constant (DC) and every whole-number harmonic.
    """
    windows = np.lib.stride_tricks.sliding_window_view(np.asarray(x, float), n)
    rotating_vector = np.exp(-2j * np.pi * np.arange(n) / n)
    return _align(2 / n * np.abs(windows @ rotating_vector), n)


def _align(values, n):
    """Give each result to its newest sample. The first n-1 samples get no result."""
    return np.concatenate([np.full(n - 1, np.nan), values])


def bit_changes(event):
    """List of (time in ms, bit name, new state) for the bits on the screen."""
    changes = []
    for name in SHOWN_BITS:
        if name in event.bits:
            states = event.bits[name]
            for i in np.flatnonzero(np.diff(states)) + 1:
                changes.append((float(event.time_ms[i]), name, int(states[i])))
    return sorted(changes, key=lambda change: change[0])


@dataclass
class KeyFacts:
    fault_type: str
    highest_phase: str
    highest_fundamental: float
    highest_one_cycle: float
    trip_text: str
    trip_detail: str
    breaker_text: str
    breaker_detail: str
    tripped: bool


def key_facts(event):
    n = event.samples_per_cycle
    peaks = {p: np.nanmax(fundamental_rms(event.currents[p], n)) for p in PHASES}
    phase = max(peaks, key=peaks.get)
    trip_text, trip_detail = _trip_fact(event)
    breaker_text, breaker_detail = _breaker_fact(event)
    return KeyFacts(
        fault_type=event.event_type,
        highest_phase=phase,
        highest_fundamental=float(peaks[phase]),
        highest_one_cycle=float(np.nanmax(one_cycle_rms(event.currents[phase], n))),
        trip_text=trip_text,
        trip_detail=trip_detail,
        breaker_text=breaker_text,
        breaker_detail=breaker_detail,
        tripped=bool(event.bits.get("TRIP", np.zeros(1)).any()),
    )


def _first_on(event, name):
    """Index of the first sample where the bit is on, or None."""
    on = np.flatnonzero(event.bits.get(name, []))
    return int(on[0]) if len(on) else None


def _trip_fact(event):
    if "TRIP" not in event.bits:
        return "Not available", "This file has no TRIP bit"
    trip = _first_on(event, "TRIP")
    if trip is None:
        return "No trip in record", "TRIP stayed off"
    if trip == 0:
        return "On at start of record", "TRIP came on before the record began"

    on_at_trip = [b for b in PICKUP_BITS if b in event.bits and event.bits[b][trip]]
    detail = "On at trip: " + (", ".join(on_at_trip) or "none of " + ", ".join(PICKUP_BITS))
    pickups = [i for i in (_first_on(event, b) for b in PICKUP_BITS) if i is not None and i <= trip]
    if not pickups:
        return "No pickup before trip", detail
    if min(pickups) == 0:
        return "Pickup before record", detail
    return f"{whole(event.time_ms[trip] - event.time_ms[min(pickups)])} ms after pickup", detail


def _breaker_fact(event):
    source = "From the relay record"
    if "52A" not in event.bits:
        return "Not available", "This file has no 52A bit"
    closed = event.bits["52A"]
    if not closed.any():
        return "Open for whole record", source
    openings = np.flatnonzero(np.diff(closed) == -1) + 1
    trip = _first_on(event, "TRIP")
    after_trip = [i for i in openings if trip is not None and i >= trip]
    if after_trip:
        return f"{whole(event.time_ms[after_trip[0]] - event.time_ms[trip])} ms after trip", source
    if len(openings):
        return f"Opened at {whole(event.time_ms[openings[0]])} ms", "Counted from the trigger"
    if trip is not None and not closed[trip]:
        return "Open before trip", source
    return "Stayed closed", source


def whole(value):
    """Round half up. Python's own rounding turns 62.5 into 62."""
    return int(np.floor(value + 0.5))
