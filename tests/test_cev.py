"""Spec test 1, plus file reading and settings."""
from datetime import datetime

import pytest

import cev


def test_1_sample_file(sample_bytes):
    event = cev.read_cev(sample_bytes)
    assert event.sample_count == 256
    assert event.trigger_row == 80
    assert event.event_type == "BG"
    assert event.bad_checksum_lines == []
    assert event.relay_model == "SEL-351A"
    assert event.trigger_time == datetime(2026, 9, 14, 21, 32, 6, 420000)
    assert event.time_ms[event.trigger_index] == 0


def test_one_changed_digit_is_caught(sample_bytes):
    lines = sample_bytes.split(b"\r\n")
    lines[49] = lines[49].replace(b"125", b"126", 1)
    assert cev.read_cev(b"\r\n".join(lines)).bad_checksum_lines == [50]


def test_changed_setting_is_caught(sample_bytes):
    damaged = sample_bytes.replace(b"50P1P  = 20.00", b"50P1P  = 30.00")
    assert cev.read_cev(damaged).bad_checksum_lines == [265]   # start of the settings block


def test_settings(sample_bytes):
    rows = {row[1]: row[2:] for row in cev.settings_table(cev.read_cev(sample_bytes).settings_text)}
    assert rows["51PP"] == ("5.00", "600 A")
    assert rows["51GP"] == ("2.00", "240 A")
    assert rows["50P1P"] == ("20.00", "2,400 A")
    assert rows["50G1P"] == ("15.000", "1,800 A")
    assert rows["TR"] == ("51PT + 51GT + 50P1 + 50G1", "")


def test_missing_setting_and_sel751_names():
    rows = {row[0]: row[1:] for row in cev.settings_table("CTR    := 1\nCTR = 80\n51P1P = 6.00\n50P1P = OFF")}
    assert rows["Phase time-overcurrent pickup"] == ("51P1P", "6.00", "480 A")
    assert rows["Phase instantaneous"] == ("50P1P", "OFF", "")
    assert rows["Trip equation"] == ("TR", "Not found", "")


@pytest.mark.parametrize("damage, message", [
    (lambda b: b"", "not a CEV"),
    (lambda b: b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 20, "not a CEV"),
    (lambda b: b"Type,Date/Time\nSCADA,9/14/2026\n" * 10, "not a CEV"),
    (lambda b: b.replace(b'">"', b'" "').replace(b",>,", b", ,"), "no trigger row"),
    (lambda b: b[:20000], "cut off"),
    (lambda b: b.replace(b"60.00,16,16,16", b"60.00,0,16,16"), "samples per cycle"),
    (lambda b: b.replace(b"9,14,2026,21", b"9,44,2026,21"), "date and time"),
])
def test_7_wrong_relay_file_gives_a_clear_message(sample_bytes, damage, message):
    with pytest.raises(cev.CevError, match=message):
        cev.read_cev(damage(sample_bytes))
