"""Load every case in test_cases/ on the real screen. The checklist is in its README."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

import make_cases

ROOT = Path(__file__).parent.parent
CASES = ROOT / "test_cases"
SAMPLE_CEV = ROOT / "sample_data" / "feeder_1201_sample_RAW.CEV"


def load(feeder, station="Maple", **paths):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.text_input(key="feeder").set_value(feeder)
    app.text_input(key="station").set_value(station)
    app.number_input(key="hours").set_value(-7.0)
    for key, path in paths.items():
        app.file_uploader(key=f"file_{key}").upload(path.name, path.read_bytes())
    app.run()
    assert not app.exception
    return app, " ".join(block.proto.body for block in app.get("html"))


def folder(name):
    return {"cev": CASES / name / "relay.CEV",
            **{key: CASES / name / f"{key}.csv" for key in ("ems", "soc", "devices")}}


def test_files_match_the_script():
    for name, body in make_cases.files().items():
        on_disk = (CASES / name).read_bytes()
        if name.endswith(".csv"):       # Git may change line endings in these
            on_disk = on_disk.replace(b"\r\n", b"\n")
        assert on_disk == body, name


def test_1_a_phase_fault():
    app, page = load("1305", "Cedar", **folder("1_a_phase_fault"))
    assert not app.error and not app.warning
    for text in ("Feeder 1305 event", "<b>AG</b>", "3,749 A", "IA fundamental", "4 ms after pickup",
                 "63 ms after trip", "open at 02:15:41 and closed at 02:15:46", "F-207"):
        assert text in page


def test_2_fuse_clears_and_nothing_trips():
    app, page = load("1201", **folder("2_fuse_clears_no_trip"))
    assert not app.error and not app.warning
    for text in ("No trip in record", "Stayed closed", "1,576 A", "IB fundamental",
                 "did not issue a trip", "EMS has no open or close entry for breaker 1201"):
        assert text in page


def test_3_damaged_file():
    app, page = load("1201", cev=CASES / "3_damaged_file" / "relay.CEV")
    assert "1 line(s) of the CEV file: 50." in app.warning[0].value
    assert len(app.info) == 3
    assert "3,749 A" in page


def test_4_month_of_logs_is_not_filtered():
    """Records a known limit. Change this test when a date filter is added."""
    _, page = load("1201", cev=SAMPLE_CEV, ems=CASES / "4_month_of_logs" / "ems.csv")
    assert "09/01/2026 07:15:01" in page and "09/21/2026 03:41:20" in page
    assert "open at 03:41:20 and closed at 03:41:25" in page


def test_5_bad_logs():
    app, page = load("1201", cev=SAMPLE_CEV, ems=CASES / "5_bad_logs" / "ems_missing_column.csv",
                     soc=CASES / "5_bad_logs" / "soc_bad_time.csv")
    messages = " ".join(error.value for error in app.error)
    assert "missing these columns: Value" in messages and "sometime Monday" in messages
    assert "3,749 A" in page


def test_6_wrong_kind_of_file():
    app, _ = load("1201", cev=ROOT / "sample_data" / "ems_log.csv")
    assert "not a CEV" in app.error[0].value
