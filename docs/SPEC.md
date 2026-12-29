# Feeder Event Viewer: build spec, version 1

A small Python app that reads one relay event file and two operations logs, then shows what the records say about one feeder event on a single screen.

**Target:** the app should look like `sample_screen.html`. Open it first.

## Ground rules

- Python only. No AI or machine learning, and no internet calls while it runs.
- Show facts only: values measured by the relay, values calculated from them, and log entries as written. No root cause, no "correct" or "incorrect" operation, no predictions.
- One feeder and one CEV file per event.
- Use only the fictional sample data in the public repository.

## Tools

`streamlit` (screen), `plotly` (charts), `pandas`, `numpy`, `pytest`

```
app.py            screen only, no calculations
cev.py            read and check the CEV file
calc.py           RMS calculations
logs.py           read EMS and SOC logs, build the timeline
oneline.py        draw the one-line as SVG
sample_data/      the four sample files
tests/            tests listed below
README.md
```

## Inputs

| File | Notes |
|---|---|
| Relay event, raw CEV | SEL-351 family first, then SEL-751 |
| EMS log, CSV | Columns: Type, Date/Time, Origin, Description, Event, Value. Keep rows whose Description contains the feeder number |
| SOC log, CSV | Columns: Time, Event, Station/, Log Remarks, Information. **The header takes two rows**, so skip the second one |
| Devices, CSV | order, type, name, on_tap, status, fault_here. The user fills this in from the SOC log |

The user also enters the feeder number, the station name and the hours between relay clock and local time (-7 in the sample). Times may or may not include seconds, so accept both.

Add a **Load sample event** button, so a visitor sees a result in one click.

## Reading the CEV file

Use Python's `csv` module with `latin-1` encoding.

| Line | Content |
|---|---|
| 2 | Relay model and firmware (FID) |
| 4 | Month, day, year, hour, minute, second, millisecond |
| 6 | Frequency, analog samples per cycle, digital samples per cycle, cycles, event type, location, ... |
| 7 | Column names. The last name field holds all relay bit names, separated by spaces |
| 8 onward | One line per sample, until the line that starts with `"SETTINGS"` |
| After `"SETTINGS"` | One long quoted text block with the relay settings |

- **Trigger:** the row with `>` in the TRIG column is time zero. Version 1 treats the line 4 time as the time of this row.
- **Time of a sample (ms):** (row - trigger row) x 1000 / (samples per cycle x 60).
- **Samples per cycle:** read it from line 6. Do not hard-code 16.
- **Relay bits:** convert the hex text to binary, padded to the number of names. The first (leftmost) bit belongs to the first name. `*` means unused.
- **Checksum:** each line ends with a 4-character hex value. It equals the sum of the character codes of everything before that field's opening quote, kept to 16 bits. Show a warning if a line fails.
- **Settings:** find `NAME = value` pairs. TR is a full line, so read it to the end of the line.

## Calculations

`N` = samples per cycle. `x` = the latest N samples. The result belongs to the newest sample, and the first N-1 samples have no result.

These files store samples so that the peak of a sine wave equals its RMS value. That is why the factors below look unusual.

| Result | Formula |
|---|---|
| Waveform, A | sample x sqrt(2) |
| 1-cycle RMS (includes DC offset and harmonics) | sqrt(2) x sqrt(sum(x^2) / N) |
| Fundamental RMS | (2 / N) x abs(sum(x[n] x exp(-j 2 pi n / N))) |

**SEL-751:** check the sample scaling, column names and setting names against a real file before using these formulas. They have been checked on SEL-351A files only.

## Screen, top to bottom

1. **Title and one factual summary.** Breaker open and close times (EMS), event type and trip or no trip (relay), and one SOC entry that the user picks from a list.
2. **Four key facts**
   - Fault type: event type from line 6
   - Highest phase current: fundamental, with 1-cycle RMS below it
   - Relay trip: time from first pickup to TRIP, and which elements were on. If TRIP never turns on, show "No trip in record"
   - Breaker contact 52A: time from TRIP to open, or "Stayed closed"
3. **One-line.** Station, then devices in order. Draw `on_tap = yes` devices on a branch. Put the fault mark at `fault_here = yes`. Symbols: breaker, switch, fuse, Vista.
4. **Relay record.** Three charts on one time axis: all current waveforms, RMS for the selected phase, and relay bits (51P, 51G, 50P1, 50G1, TRIP, 52A).
5. **Timeline.** Relay, EMS and SOC in one table, sorted by local time, with a color for each source. Entries without seconds go at the end of their minute. Show the date when an event covers more than one day.
6. **Relay settings.** Name, value, and primary amps (value x CTR) for pickups. If a setting is missing, show "Not found".

| Setting | SEL-351A name | SEL-751 name (confirm with a real file) |
|---|---|---|
| CT ratio | CTR | CTR |
| Phase time-overcurrent: pickup, curve, time dial | 51PP, 51PC, 51PTD | 51P1P, 51P1C, 51P1TD |
| Ground time-overcurrent: pickup, curve, time dial | 51GP, 51GC, 51GTD | 51G1P, 51G1C, 51G1TD |
| Instantaneous pickups | 50P1P, 50G1P | 50P1P, 50G1P |
| Reclosing | E79 | E79 |
| Trip equation | TR | TR |

## Tests: done means these pass

1. The sample CEV gives 256 samples, trigger at row 80, event type BG, and every checksum passes.
2. Results match `expected_results.json` within 0.5 A.
3. Sine wave of amplitude 100: both RMS results are 100.
4. The same sine plus a constant 50: fundamental 100, 1-cycle RMS 122.5.
5. The same sine plus a second harmonic of 50: fundamental 100, 1-cycle RMS 111.8.
6. A file with TRIP always off shows "No trip in record" and does not crash.
7. A missing or wrong file shows a clear message, not a Python error.

## Five-day plan

| Day | Finish |
|---|---|
| 1 | `cev.py`, test 1 |
| 2 | `calc.py`, tests 2 to 5 |
| 3 | Key facts, charts, settings table |
| 4 | Logs, timeline, one-line |
| 5 | Tests 6 and 7, README with a screenshot, put it online with the sample data |

**README:** what it does, one screenshot, how to run it, how the two RMS values differ, how it was tested, and a clear note that all data is fictional.

## Later versions, not now

Several CEV files or feeders, voltage and direction, fuse and relay curves, protection check, outage information, PDF export, other relay models.
