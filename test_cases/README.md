# Test cases to load by hand

Fictional events for checking the app. Start it, drag the files into the boxes on the left, and compare the screen with the "Expect" list. Reload the page between cases to clear the old files.

Use **-7** for "Hours from relay clock to local time" in every case.

## 1. A phase fault on another feeder

Load all four files from `1_a_phase_fault`. Feeder **1305**, station **Cedar**.

- [ ] Fault type is AG
- [ ] Highest phase current is 3,749 A, on IA
- [ ] Relay trip is 4 ms after pickup, and the breaker contact opens 63 ms after trip
- [ ] Summary says breaker 1305 opened at 02:15:41 and closed at 02:15:46
- [ ] One-line shows Cedar, with the fault past fuse F-207

## 2. A fuse clears the fault and the breaker never trips

Load all four files from `2_fuse_clears_no_trip`. Feeder **1201**, station **Maple**.

- [ ] Relay trip says "No trip in record"
- [ ] Breaker contact says "Stayed closed"
- [ ] Highest phase current is 1,576 A, on IB
- [ ] Load current is still flowing at the end of the waveform. In the sample event it drops to zero
- [ ] Summary says EMS has no open or close entry for breaker 1201

Why no trip: 51P and 51G picked up, so their timers started, but the fuse cleared the fault first. The current stayed below the instantaneous settings of 2,400 A (phase) and 1,800 A (ground).

## 3. A damaged relay file

Load `3_damaged_file/relay.CEV` only. Feeder **1201**. One current value was changed after the file was written.

- [ ] A warning says the checksum is wrong on line 50
- [ ] The event still shows, and each missing log is named

## 4. A month of logs

Load `sample_data/feeder_1201_sample_RAW.CEV` and `4_month_of_logs/ems.csv`. Feeder **1201**.

- [ ] The timeline shows dates and includes entries from September 1 to 21
- [ ] The summary also lists a breaker operation from September 21, a different event

This is a known limit, because the app does not filter logs by date.

## 5. Logs that cannot be read

Load `sample_data/feeder_1201_sample_RAW.CEV`, then both files from `5_bad_logs`. Feeder **1201**.

- [ ] EMS: a message says the Value column is missing
- [ ] SOC: a message names the time "sometime Monday"
- [ ] The relay data still shows

## 6. The wrong kind of file

Load `sample_data/ems_log.csv` in the **Relay event** box. Feeder **1201**.

- [ ] A message says it is not a CEV relay event file

`tests/test_cases.py` checks the same cases automatically. `tests/make_cases.py` builds the files.
