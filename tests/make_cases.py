"""Build the files in test_cases/ from the sample event. All data is fictional.

    python tests/make_cases.py

Only the parts the app reads are changed (currents, shown relay bits, event
type, date and feeder name). Voltages and other relay bits are left as they were.
"""
import csv
import io
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import calc  # noqa: E402
import cev  # noqa: E402

SAMPLE = ROOT / "sample_data"
OUT = ROOT / "test_cases"
RELAY = (SAMPLE / "feeder_1201_sample_RAW.CEV").read_bytes()
FIRST = 7                                  # samples start on line 8
COUNT = cev.read_cev(RELAY).sample_count


def checksum(body):
    return f'"{sum(body) & 0xFFFF:04X}"'.encode()


def resign(line):
    """Give a changed line a correct checksum, as the relay would have written it."""
    body = line[:line.rindex(b'"', 0, -1)]
    return body + checksum(body)


def edit_relay(currents=None, bits=None, header=None, swaps=()):
    """Return the sample relay file with some values replaced and checksums fixed."""
    data = RELAY
    for old, new in swaps:
        assert old in data, old
        data = data.replace(old, new)
    head, marker, settings = data.partition(b'"SETTINGS"')
    lines = head.split(b"\r\n")
    names = next(csv.reader(io.StringIO(lines[6].decode())))
    bit_names = names[-2].split()
    for number, text in (header or {}).items():
        lines[number - 1] = text.encode() + b',"0000"'
    for i in range(COUNT):
        fields = lines[FIRST + i].split(b",")
        for name, values in (currents or {}).items():
            fields[names.index(name)] = f"{values[i]:.0f}".encode()
        raw = fields[-2].strip(b'"')
        word = int(raw, 16)
        for name, states in (bits or {}).items():
            mask = 1 << (len(bit_names) - 1 - bit_names.index(name))
            word = word | mask if states[i] else word & ~mask
        fields[-2] = f'"{word:0{len(raw)}X}"'.encode()
        lines[FIRST + i] = b",".join(fields)
    lines = [resign(line) if line else line for line in lines]
    first, _, block = (marker + settings).partition(b"\n")
    body = block.rstrip()
    return b"\r\n".join(lines) + first + b"\n" + resign(body) + block[len(body):]


def a_phase_fault():
    """The sample fault moved to A phase, on another feeder and date."""
    event = cev.read_cev(RELAY)
    return edit_relay(
        currents={"IA": event.currents["IB"], "IB": event.currents["IA"]},
        header={4: "10,2,2026,9,15,40,250",
                6: '60.00,16,16,16,"AG",2.31, , ,3361,181,190,1,3254,3242'},
        swaps=[(b"FEEDER 1201", b"FEEDER 1305")])


def fuse_clears():
    """A smaller fault that a fuse clears. The relay picks up but never trips."""
    event = cev.read_cev(RELAY)
    n = event.samples_per_cycle
    load = {p: np.resize(event.currents[p][:n], COUNT) for p in calc.PHASES}
    # The breaker opened in the sample. Here load carries on after the fault ends.
    extra = (event.currents["IB"] - load["IB"]) * 0.4
    extra[event.time_ms < -8] = 0
    extra[event.time_ms > 54] = 0
    currents = {**load, "IB": load["IB"] + extra}
    currents["IG"] = sum(currents.values())
    late = int(np.searchsorted(event.time_ms, 48))
    ib, ig = (calc.fundamental_rms(currents[c], n)[late] for c in ("IB", "IG"))
    never, always = np.zeros(COUNT, int), np.ones(COUNT, int)
    return edit_relay(
        currents=currents,
        bits={"TRIP": never, "50P1": never, "50G1": never, "52A": always},
        header={4: "9,20,2026,18,5,12,100",
                6: f'60.00,16,16,16,"BG",2.31, , ,181,{ib:.0f},190,1,{ig:.0f},{ig:.0f}'})


def damaged():
    """One current value changed after the relay wrote the file. Checksum left alone."""
    lines = RELAY.split(b"\r\n")
    lines[49] = lines[49].replace(b"125", b"126", 1)
    return b"\r\n".join(lines)


EMS_HEAD = "Type,Date/Time,Origin,Description,Event,Value\n"
SOC_HEAD = "Time,Event,Station/,Log Remarks,Information\n,,Feeder,,Source\n"
DEVICE_HEAD = "order,type,name,on_tap,status,fault_here\n"


def month_of_ems():
    """The sample EMS log inside three weeks of unrelated entries for the same feeder."""
    before = "".join(f"SCADA Event,9/{day}/2026 07:15:0{day % 10},MAPLE,MP 13 FDR 1201 Recloser,"
                     f'"operator2, Operator Control",{state}\n'
                     for day in (1, 4, 8, 11) for state in ("Disabled", "Enabled"))
    storm = ("SCADA Event,9/21/2026 03:41:20,MAPLE,MP 13 BKR 1201 Status,DEVICE CHANGE OF STATE,Open\n"
             "SCADA Event,9/21/2026 03:41:25,MAPLE,MP 13 BKR 1201 Status,DEVICE CHANGE OF STATE,Closed\n")
    sample = (SAMPLE / "ems_log.csv").read_text().split("\n", 1)[1].rstrip("\n") + "\n"
    return EMS_HEAD + before + sample + storm


def files():
    """Every file as {path inside test_cases: bytes}."""
    text = {
        "1_a_phase_fault/ems.csv": EMS_HEAD +
            "SCADA Event,10/2/2026 02:15:41,CEDAR,CD 22 BKR 1305 Status,DEVICE CHANGE OF STATE,Open\n"
            "SCADA Event,10/2/2026 02:15:46,CEDAR,CD 22 BKR 1305 Status,DEVICE CHANGE OF STATE,Closed\n",
        "1_a_phase_fault/soc.csv": SOC_HEAD +
            "10/2/2026 02:16,2026-0002,1305,EMS indicates Bkr 1305 cycled once @ Cedar.,EMS\n"
            '10/2/2026 03:05,2026-0002,1305,"Crew reports Fuse F-207 blown, A phase. Bird on transformer.",CREW\n',
        "1_a_phase_fault/devices.csv": DEVICE_HEAD +
            "1,breaker,Bkr 1305,no,Closed,no\n2,fuse,F-207,yes,Blown,yes\n3,switch,Sw 415,no,Closed,no\n",
        "2_fuse_clears_no_trip/ems.csv": EMS_HEAD +
            "SCADA Event,9/20/2026 11:05:14,MAPLE,MP 13 FDR 1201 Current,HIGH LIMIT,Alarm\n"
            "SCADA Event,9/20/2026 11:05:18,MAPLE,MP 13 FDR 1201 Current,RETURN TO NORMAL,Clear\n",
        "2_fuse_clears_no_trip/soc.csv": SOC_HEAD +
            "9/20/2026 11:20,2026-0003,1201,Customer reports no power. Crew sent.,CALL\n"
            '9/20/2026 11:58,2026-0003,1201,"Crew reports Fuse F-122 blown, B phase. Breaker did not operate.",CREW\n',
        "2_fuse_clears_no_trip/devices.csv": DEVICE_HEAD +
            "1,breaker,Bkr 1201,no,Closed,no\n2,switch,Sw 310,no,Closed,no\n3,fuse,F-122,yes,Blown,yes\n",
        "4_month_of_logs/ems.csv": month_of_ems(),
        "5_bad_logs/ems_missing_column.csv": "Type,Date/Time,Origin,Description,Event\n"
            "SCADA Event,9/14/2026 14:32:08,MAPLE,MP 13 BKR 1201 Status,DEVICE CHANGE OF STATE\n",
        "5_bad_logs/soc_bad_time.csv": SOC_HEAD +
            "sometime Monday,2026-0001,1201,Crew sent to patrol.,CREW\n",
    }
    return {
        "1_a_phase_fault/relay.CEV": a_phase_fault(),
        "2_fuse_clears_no_trip/relay.CEV": fuse_clears(),
        "3_damaged_file/relay.CEV": damaged(),
        **{name: body.encode() for name, body in text.items()},
    }


if __name__ == "__main__":
    for name, body in files().items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        print(path.relative_to(ROOT))
