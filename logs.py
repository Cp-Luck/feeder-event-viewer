"""Read the EMS log, SOC log and device list, and build one timeline."""
import io
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

from calc import bit_changes

EMS_COLUMNS = ["Type", "Date/Time", "Origin", "Description", "Event", "Value"]
SOC_COLUMNS = ["Time", "Event", "Station/", "Log Remarks", "Information"]
DEVICE_COLUMNS = ["order", "type", "name", "on_tap", "status", "fault_here"]
DEVICE_TYPES = ["breaker", "switch", "fuse", "vista"]


class LogError(Exception):
    """A log cannot be read. The message is written for the user."""


def _read_csv(data, columns, label):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    try:
        table = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False,
                            index_col=False, skipinitialspace=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError):
        raise LogError(f"The {label} is not a readable CSV file.") from None
    table.columns = table.columns.str.strip()
    missing = [c for c in columns if c not in table.columns]
    if missing:
        raise LogError(f"The {label} is missing these columns: {', '.join(missing)}.")
    return table[columns].apply(lambda column: column.str.strip())


def parse_time(text, label):
    """Return (time, has_seconds). Logs may or may not include seconds."""
    for layout, has_seconds in (("%m/%d/%Y %H:%M:%S", True), ("%m/%d/%Y %H:%M", False)):
        try:
            return datetime.strptime(text, layout), has_seconds
        except ValueError:
            pass
    raise LogError(f"The {label} has a time that cannot be read: '{text}'. "
                   "Use month/day/year hour:minute, with or without seconds.")


def _add_times(table, column, label):
    parsed = [parse_time(text, label) for text in table[column]]
    return table.assign(when=pd.Series([p[0] for p in parsed], index=table.index, dtype=object),
                        has_seconds=[p[1] for p in parsed])


def _mentions(column, feeder):
    """True where the text holds the feeder number, but not inside a longer number."""
    return column.str.contains(rf"(?<!\d){re.escape(feeder)}(?!\d)", regex=True)


def read_ems(data, feeder):
    table = _read_csv(data, EMS_COLUMNS, "EMS log")
    table = table[_mentions(table["Description"], feeder)]
    return _add_times(table, "Date/Time", "EMS log")


def read_soc(data, feeder):
    """Keep every row of each SOC event that mentions this feeder at least once."""
    table = _read_csv(data, SOC_COLUMNS, "SOC log")
    # The header takes two rows. The second one has no time.
    if len(table) and table["Time"].iloc[0] == "":
        table = table.iloc[1:]
    mentioned = _mentions(table["Station/"], feeder) | _mentions(table["Log Remarks"], feeder)
    event_ids = set(table.loc[mentioned, "Event"]) - {""}
    return _add_times(table[mentioned | table["Event"].isin(event_ids)], "Time", "SOC log")


@dataclass
class Device:
    type: str
    name: str
    on_tap: bool
    status: str
    fault_here: bool


def read_devices(data):
    table = _read_csv(data, DEVICE_COLUMNS, "device list")
    order = pd.to_numeric(table["order"], errors="coerce")
    if order.isna().any():
        raise LogError("The device list has an order value that is not a number.")
    devices = []
    for _, row in table.loc[order.sort_values(kind="stable").index].iterrows():
        kind = row["type"].lower()
        if kind not in DEVICE_TYPES:
            raise LogError(f"The device list has an unknown type: '{row['type']}'. "
                           f"Use {', '.join(DEVICE_TYPES)}.")
        devices.append(Device(kind, row["name"], row["on_tap"].lower() == "yes",
                              row["status"], row["fault_here"].lower() == "yes"))
    return devices


def breaker_operations(ems):
    """Breaker status changes from EMS as (time, 'open' or 'closed')."""
    is_status = ems["Description"].str.contains(r"\bBKR\b.*\bStatus\b", case=False, regex=True)
    is_position = ems["Value"].str.lower().isin(["open", "closed"])
    rows = ems[is_status & is_position].sort_values("when", kind="stable")
    return [(row["when"], row["Value"].lower()) for _, row in rows.iterrows()]


@dataclass
class TimelineEntry:
    when: datetime
    has_seconds: bool
    source: str
    text: str
    is_relay: bool = False

    @property
    def sort_key(self):
        # "14:32" could be any second of that minute, so it goes at the end of the minute.
        return self.when if self.has_seconds else self.when + timedelta(seconds=59.999999)

    def clock_text(self, show_date):
        if self.is_relay:
            text = self.when.strftime("%H:%M:%S.%f")[:-3]
        else:
            text = self.when.strftime("%H:%M:%S" if self.has_seconds else "%H:%M")
        return self.when.strftime("%m/%d/%Y ") + text if show_date else text


def build_timeline(event, hours_to_local, ems=None, soc=None):
    """Put relay, EMS and SOC entries in one list, sorted by local time."""
    entries = []
    trigger_local = event.trigger_time + timedelta(hours=hours_to_local)
    by_time = {}
    for ms, bit, state in bit_changes(event):
        by_time.setdefault(ms, []).append(f"{bit} {'on' if state else 'off'}")
    for ms, texts in by_time.items():
        entries.append(TimelineEntry(trigger_local + timedelta(milliseconds=ms), True,
                                     "Relay", ", ".join(texts), is_relay=True))
    if ems is not None:
        for _, row in ems.iterrows():
            entries.append(TimelineEntry(row["when"], row["has_seconds"], "EMS",
                                         f"{row['Description']}: {row['Event']}, {row['Value']}"))
    if soc is not None:
        for _, row in soc.iterrows():
            entries.append(TimelineEntry(row["when"], row["has_seconds"], "SOC", row["Log Remarks"]))
    return sorted(entries, key=lambda entry: entry.sort_key)


def spans_several_days(entries):
    return len({entry.when.date() for entry in entries}) > 1
