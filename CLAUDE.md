# Feeder Event Viewer

A Streamlit app that shows one feeder fault from a relay event file, an EMS log and a dispatcher (SOC) log. Use fictional data only. Never add real utility data.

## Commands

On Mac or Linux use `.venv/bin/python` in place of `.venv\Scripts\python`.

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m pytest        # 53 tests
    py start_viewer.py                     # start the app and open the browser

## Project notes

Spec: `docs/SPEC.md`. Target look: `docs/sample_screen.html`. Concepts: `docs/relay_concepts.md`. File roles: `README.md`.

- Rules from the spec: no AI in the app, no internet calls while it runs, and facts only (no root cause or judgment of the protection). `app.py` is the screen only; calculations go in `calc.py`.
- Version 1 is done. All seven acceptance tests in the spec pass.
- CEV samples are stored so that a sine wave's peak equals its RMS value. That is why `calc.py` has an extra square root of 2. Do not "fix" it.
- The highest fundamental current, 3,749 A, is a brief overshoot from decaying DC offset. The relay's own figure is 3,361 A, taken later. `calc.py` matches the relay within 1 A at that point.
- Every CEV line has a checksum. Do not reformat or change line endings in `sample_data/*.CEV`.
- SEL-751 files are untested. Check scaling, column names and setting names against a real file first.
- The logs are not filtered by date. That is a suggested next feature for the owner to build, not one they have agreed to.
