"""Run the real screen without a browser (spec tests 6 and 7 as a user sees them)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")
SAMPLE = Path(__file__).parent.parent / "sample_data"


@pytest.fixture
def app():
    return AppTest.from_file(APP, default_timeout=60).run()


def html(app):
    return " ".join(block.proto.body for block in app.get("html"))


def with_relay_file(app, data):
    app.text_input(key="feeder").set_value("1201")
    app.file_uploader(key="file_cev").upload("event.CEV", data)
    return app.run()


def test_load_sample_in_one_click(app):
    app.button[0].click().run()
    assert not app.exception and not app.error and not app.warning
    page = html(app)
    for text in ("BG", "3,749 A", "4,454 A", "4 ms after pickup", "63 ms after trip",
                 "open at 14:32:08 and closed at 14:32:13", "Fuse F-118 blown", "data:image/svg+xml"):
        assert text in page


def test_first_screen_has_no_error(app):
    assert not app.exception and not app.error


def test_6_no_trip_on_screen(app, no_trip_bytes):
    with_relay_file(app, no_trip_bytes)
    assert not app.exception
    assert "No trip in record" in html(app)


def test_7_wrong_relay_file_on_screen(app):
    with_relay_file(app, (SAMPLE / "ems_log.csv").read_bytes())
    assert not app.exception
    assert "not a CEV" in app.error[0].value


def test_7_wrong_and_missing_logs_on_screen(app, sample_bytes):
    with_relay_file(app, sample_bytes)
    assert not app.exception
    assert len(app.info) == 3      # each missing log is named
    app.file_uploader(key="file_ems").upload("wrong.csv", b"a,b\n1,2\n").run()
    assert not app.exception
    assert "missing these columns" in app.error[0].value


def test_missing_relay_file_on_screen(app):
    app.file_uploader(key="file_ems").upload("ems_log.csv", (SAMPLE / "ems_log.csv").read_bytes()).run()
    assert not app.exception
    assert "relay event file" in app.warning[0].value


def test_damaged_line_shows_a_warning(app, sample_bytes):
    with_relay_file(app, sample_bytes.replace(b"FEEDER 1201", b"FEEDER 1202"))
    assert not app.exception
    assert "checksum is wrong" in app.warning[0].value
