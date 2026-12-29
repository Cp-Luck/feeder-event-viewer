# Feeder Event Viewer

Reads one relay event file and two operations logs, then shows what the records say about one feeder fault on a single screen. It is a Python app with no AI, and it makes no internet calls while it runs.

**[Open the live app](https://feeder-event-viewer-tfc8uappppsrwiphyrufh9zl.streamlit.app)** and select **Load sample event**. If the app is asleep, wake it and give it a minute. Please don't upload real utility files.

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

To try other events by hand, such as a fault that a fuse clears or a damaged file, follow the checklist in [`test_cases/README.md`](test_cases/README.md). Those events are fictional, made by editing the sample.

## Lessons learned

I came to this project as a software developer who was new to electric utilities. These are the main things I took from it.

**Utility infrastructure**

- How a distribution feeder is laid out: a substation bus, a breaker, switches, and fuses on the side branches (laterals).
- Why devices are layered. In the sample event, the breaker cycled once and a fuse was found blown on the lateral where the fault was.

**Terminology**

- Relays use standard device numbers: 50 is instantaneous overcurrent, 51 is time overcurrent, and 52A is a contact that shows whether the breaker is closed.
- *Pickup* is when a relay element sees enough current to act. *Trip* is when the relay tells the breaker to open. The breaker takes a little longer to open.
- "BG" means a fault from B phase to ground.

**SCADA and operations**

- One event leaves several records. The relay has milliseconds, the EMS log has seconds, and the dispatcher's (SOC) log may only have minutes.
- Clocks have to be lined up first. The relay clock in the sample is seven hours ahead of local time.
- In a separate practice project with a simulated substation, I learned how DNP3 points, polling, events and select-before-operate fit together.

**Working with field data**

- File formats have hidden rules. CEV samples are scaled so that a sine wave's peak equals its RMS value, and every line has a checksum.
- "Fault current" depends on how it is measured. DC offset makes the 1-cycle RMS higher than the fundamental RMS early in a fault.
- A tool like this should show facts and leave the judgment to engineers.

## Limits

- One feeder and one relay file per event. Export logs that cover only that event, because the app does not filter by date.
- Checked on an SEL-351A sample only. For other models the app shows a warning.
- It shows facts only. It does not judge whether the protection worked correctly.
- Relay bits in the sample change in steps of a quarter cycle, about 4 ms, so relay times are no finer than that.
