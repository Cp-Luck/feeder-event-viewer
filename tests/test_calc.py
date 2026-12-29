"""Spec tests 2 to 6."""
import json
from pathlib import Path

import numpy as np
import pytest

import calc
import cev

EXPECTED = json.loads((Path(__file__).parent / "expected_results.json").read_text())
N = 16
ANGLE = 2 * np.pi * np.arange(5 * N) / N
SINE = 100 * np.sin(ANGLE)


@pytest.fixture
def event(sample_bytes):
    return cev.read_cev(sample_bytes)


@pytest.mark.parametrize("channel", ["IA", "IB", "IC", "IG"])
def test_2_currents_match_expected(event, channel):
    expected = EXPECTED["ch"][channel]
    x = event.currents[channel]
    fundamental = calc.fundamental_rms(x, N)
    assert np.nanmax(fundamental) == pytest.approx(expected["max_fundamental_A"], abs=0.5)
    assert np.nanmax(calc.one_cycle_rms(x, N)) == pytest.approx(expected["max_1cycle_rms_A"], abs=0.5)
    assert np.abs(calc.waveform(x)).max() == pytest.approx(expected["max_instantaneous_A"], abs=0.5)
    # expected_results.json does not say when "prefault" is. Two cycles before the trigger fits.
    before_fault = fundamental[event.trigger_index - 2 * N]
    assert before_fault == pytest.approx(expected["prefault_A"], abs=0.5)


def test_2_bits_match_expected(event):
    found = {}
    for ms, bit, state in calc.bit_changes(event):
        found.setdefault(bit, []).append((round(ms, 1), state))
    expected = {bit: [(c["ms_from_trigger"], c["state"]) for c in changes]
                for bit, changes in EXPECTED["bits"].items()}
    assert found == expected
    on = [b for b in calc.PICKUP_BITS if event.bits[b][event.trigger_index]]
    assert on == EXPECTED["on_at_trip"]


def test_fundamental_agrees_with_the_relays_own_numbers(event):
    """Line 6 holds currents the relay worked out itself: IA 181, IB 3361, IC 190, IG 3254.

    They are taken at one moment during the fault. Our results at 31 ms after
    the trigger (sample 111) give the same values, which checks the scaling.
    """
    sample = 110
    for channel, relay_value in {"IA": 181, "IB": 3361, "IC": 190, "IG": 3254}.items():
        ours = calc.fundamental_rms(event.currents[channel], N)[sample]
        assert ours == pytest.approx(relay_value, abs=1)


@pytest.mark.parametrize("signal, one_cycle", [
    (SINE, 100.0),                              # test 3
    (SINE + 50, 122.5),                         # test 4: constant offset
    (SINE + 50 * np.sin(2 * ANGLE), 111.8),     # test 5: second harmonic
], ids=["test_3_sine", "test_4_offset", "test_5_second_harmonic"])
def test_known_signals(signal, one_cycle):
    fundamental, rms = calc.fundamental_rms(signal, N), calc.one_cycle_rms(signal, N)
    assert np.isnan(fundamental[:N - 1]).all() and np.isnan(rms[:N - 1]).all()
    assert fundamental[N - 1:] == pytest.approx(100, abs=0.05)
    assert rms[N - 1:] == pytest.approx(one_cycle, abs=0.05)


def test_6_no_trip(no_trip_bytes):
    event = cev.read_cev(no_trip_bytes)
    assert event.bad_checksum_lines == []
    facts = calc.key_facts(event)
    assert facts.trip_text == "No trip in record"
    assert not facts.tripped


def test_key_facts(event):
    facts = calc.key_facts(event)
    assert (facts.fault_type, facts.highest_phase) == ("BG", "IB")
    assert facts.trip_text == "4 ms after pickup"
    assert facts.trip_detail == "On at trip: 51P, 51G, 50G1"
    assert facts.breaker_text == "63 ms after trip"


def test_breaker_stays_closed(event):
    event.bits["52A"][:] = 1
    assert calc.key_facts(event).breaker_text == "Stayed closed"
