from pathlib import Path

import pytest

import cev
import logs
from oneline import draw_oneline

SAMPLE = Path(__file__).parent.parent / "sample_data"
EMS = (SAMPLE / "ems_log.csv").read_bytes()
SOC = (SAMPLE / "soc_log.csv").read_bytes()
DEVICES = (SAMPLE / "devices.csv").read_bytes()


def test_other_feeders_are_left_out():
    ems = logs.read_ems(EMS, "1201")
    assert len(ems) == 6
    assert not ems["Description"].str.contains("1207").any()
    assert len(logs.read_ems(EMS.replace(b"1207", b"11201"), "1201")) == 6


def test_soc_second_header_row_is_skipped():
    soc = logs.read_soc(SOC, "1201")
    assert len(soc) == 4
    assert soc["Log Remarks"].iloc[0].startswith("EMS indicates")


def test_timeline_order(sample_bytes):
    entries = logs.build_timeline(cev.read_cev(sample_bytes), -7,
                                  logs.read_ems(EMS, "1201"), logs.read_soc(SOC, "1201"))
    assert [e.clock_text(False) for e in entries] == [
        "14:32:06.415", "14:32:06.420", "14:32:06.424", "14:32:06.482", "14:32:06.490",
        "14:32:08", "14:32:08", "14:32:13", "14:32:14", "14:32",
        "14:55", "14:58:30", "15:10", "16:18", "16:21:12"]
    assert entries[1].text == "51P on, 50G1 on, TRIP on"
    assert not logs.spans_several_days(entries)
    # A relay clock set to the wrong zone can move entries to another day.
    shifted = logs.build_timeline(cev.read_cev(sample_bytes), 5, logs.read_ems(EMS, "1201"))
    assert logs.spans_several_days(shifted)


def test_breaker_operations():
    found = [(f"{when:%H:%M:%S}", state) for when, state
             in logs.breaker_operations(logs.read_ems(EMS, "1201"))]
    assert found == [("14:32:08", "open"), ("14:32:13", "closed")]


@pytest.mark.parametrize("reader", [lambda b: logs.read_ems(b, "1201"),
                                    lambda b: logs.read_soc(b, "1201"), logs.read_devices])
@pytest.mark.parametrize("data", [b"", b"a,b\n1,2\n", b"\x89PNG\x00\xff\xfe" * 50])
def test_7_wrong_csv_gives_a_clear_message(reader, data):
    with pytest.raises(logs.LogError):
        reader(data)


def test_7_unreadable_time_is_named():
    with pytest.raises(logs.LogError, match="sometime"):
        logs.read_ems(EMS.replace(b"9/14/2026 14:32:13", b"sometime"), "1201")


def test_oneline_uses_the_device_list_and_escapes_text():
    devices = logs.read_devices(DEVICES)
    assert [d.name for d in devices] == ["Bkr 1201", "Sw 310", "F-118", "V-42"]
    svg = draw_oneline("Maple", devices)
    assert svg.count("Fault location") == 1
    devices[0].name = "<script>"
    assert "<script>" not in draw_oneline("Maple", devices)
