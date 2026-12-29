# Feeder Event Viewer

Reads one relay event file and two operations logs, then shows what the records say about one feeder fault on a single screen. It is a Python app with no AI, and it makes no internet calls while it runs.

**All data in this repository is fictional.** The feeder, devices, people and events are made up.

![The app showing the sample event](docs/screenshot.png)

## Run it

Needs Python 3.11 or newer.

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

After setup, `python start_viewer.py` does the last step for you: it uses `.venv`, skips Streamlit's first-run email prompt and opens the browser.

Select **Load sample event**, or add your own files on the left.

## Files

| File | Job |
|---|---|
| `cev.py` | Read the relay file, check every checksum, find the trigger, unpack relay bits and settings |
| `calc.py` | Waveform, 1-cycle RMS, fundamental RMS and the key facts |
| `logs.py` | Read the EMS log, SOC log and device list, and build the timeline |
| `oneline.py` | Draw the one-line as SVG |
| `app.py` | The screen only |
| `start_viewer.py` | Start the app and open the browser |
| `docs/relay_concepts.md` | The protection ideas behind the screen |

## Two RMS values

- **1-cycle RMS** is the heating value of the whole current over the last cycle. It includes DC offset and harmonics.
- **Fundamental RMS** keeps only the 60 Hz part. It fully rejects a constant offset and harmonics. A fault's DC offset decays, so a little still leaks through in the first cycles.

CEV samples are stored so that the peak of a sine wave equals its RMS value. That is why the formulas in `calc.py` carry an extra square root of 2.

## Tests

Run `python -m pytest`. The tests cover:

1. The sample file: 256 samples, trigger at row 80, event type BG, every checksum correct
2. Currents and relay bits against `tests/expected_results.json`, within 0.5 A
3. A pure sine wave
4. A sine wave plus a constant offset
5. A sine wave plus a second harmonic
6. A file where TRIP never turns on
7. Missing, wrong and damaged files

One more test compares the fundamental RMS with the currents the relay itself wrote in line 6 of the file. They agree within 1 A on IA, IB, IC and IG.

## Limits

- One feeder and one relay file per event. Export logs that cover only that event, because the app does not filter by date.
- Checked on an SEL-351A sample only. For other models the app shows a warning.
- It shows facts only. It does not judge whether the protection worked correctly.
- Relay bits in the sample change in steps of a quarter cycle, about 4 ms, so relay times are no finer than that.
