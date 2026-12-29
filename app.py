"""Feeder Event Viewer: the screen. Calculations live in calc.py, reading in cev.py and logs.py.

Run with:  streamlit run app.py
"""
from base64 import b64encode
from datetime import timedelta
from html import escape
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import streamlit as st

import calc
import cev
import logs
from oneline import draw_oneline

SAMPLE_DIR = Path(__file__).parent / "sample_data"
SAMPLE_FILES = {
    "cev": "feeder_1201_sample_RAW.CEV",
    "ems": "ems_log.csv",
    "soc": "soc_log.csv",
    "devices": "devices.csv",
}
FILE_LABELS = {
    "cev": "Relay event (raw CEV)",
    "ems": "EMS log (CSV)",
    "soc": "SOC log (CSV)",
    "devices": "Devices (CSV)",
}
CHANNEL_COLORS = {"IA": "#257de0", "IB": "#f47230", "IC": "#00b894", "IG": "#444b55"}
SOURCE_COLORS = {"Relay": "#6a4ce2", "EMS": "#008a17", "SOC": "#f2a600"}
GRID = "#e9ecf0"

STYLE = """<style>
[data-testid="stMainBlockContainer"]{max-width:1080px;padding-top:4.5rem}
[data-testid="stMain"] h3{font-size:18px;padding:1rem 0 0}
.fev{color:#1b2430;font-size:15px;line-height:1.5}
.fev h1{font-size:27px;line-height:1.2;margin:0 0 4px;padding:0;font-weight:700}
.fev .muted{color:#5d6673;margin:0 0 14px}
.fev .summary{font-size:16.5px;margin:0;max-width:78ch}
.fev .tiles{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid #dde1e7;border-radius:7px}
.fev .tile{padding:13px 15px;border-left:1px solid #dde1e7}.fev .tile:first-child{border-left:0}
.fev .tile span{display:block;font-size:13px;color:#5d6673}
.fev .tile b{display:block;font-size:21px;line-height:1.3}
.fev .scroll{overflow-x:auto}.fev .oneline{min-width:680px;width:100%;display:block}
.fev table{border-collapse:collapse;width:100%;font-size:14px}
.fev th{text-align:left;font-size:12.5px;color:#5d6673;border-bottom:1px solid #aab1bb;padding:6px 14px 6px 0}
.fev td{border-bottom:1px solid #dde1e7;padding:7px 14px 7px 0;vertical-align:top}
.fev .time,.fev .source{white-space:nowrap;font-variant-numeric:tabular-nums}
.fev .source i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
@media(max-width:820px){.fev .tiles{grid-template-columns:1fr 1fr}.fev .tile:nth-child(3){border-left:0}
.fev .tile:nth-child(n+3){border-top:1px solid #dde1e7}}
</style>"""


def show_html(content):
    st.html(f'{STYLE}<div class="fev">{content}</div>')


# ---------- Inputs ----------

def load_sample():
    st.session_state.update(use_sample=True, feeder="1201", station="Maple", hours=-7.0)


def leave_sample():
    st.session_state.use_sample = False


def sidebar_inputs():
    """Return ({file key: bytes}, feeder number, station, hours to local time)."""
    with st.sidebar:
        st.header("Feeder Event Viewer")
        st.button("Load sample event", on_click=load_sample, type="primary", width="stretch")
        uploads = {key: st.file_uploader(label, key=f"file_{key}", on_change=leave_sample)
                   for key, label in FILE_LABELS.items()}
        feeder = st.text_input("Feeder number", key="feeder").strip()
        station = st.text_input("Station name", key="station").strip()
        st.session_state.setdefault("hours", 0.0)
        hours = st.number_input("Hours from relay clock to local time", key="hours",
                                min_value=-24.0, max_value=24.0, step=1.0, format="%g")
        if st.session_state.get("use_sample"):
            st.caption("Sample event loaded. The feeder, devices and all data are fictional.")
            files = {key: (SAMPLE_DIR / name).read_bytes() for key, name in SAMPLE_FILES.items()}
        else:
            files = {key: upload.getvalue() for key, upload in uploads.items() if upload}
    return files, feeder, station, hours


def read_optional(files, key, reader, *args):
    """Read one CSV. The relay data is still shown if a log is missing or wrong."""
    if key not in files:
        st.info(f"{FILE_LABELS[key]}: no file loaded.")
        return None
    try:
        return reader(files[key], *args)
    except logs.LogError as error:
        st.error(str(error))
        return None


# ---------- Parts of the screen, top to bottom ----------

def show_title(event, facts, feeder, station, hours, ems, soc, soc_entry):
    local = event.trigger_time + timedelta(hours=hours)
    details = [f"{local:%A, %b} {local.day}, {local.year}" + (f", {station}" if station else "")]
    if soc is not None:
        ids = [i for i in dict.fromkeys(soc["Event"]) if i]
        if ids:
            details.append("SOC event " + ", ".join(ids))
    details.append(f"Relay: {event.relay_model}")

    summary = []
    if ems is not None:
        operations = logs.breaker_operations(ems)
        if operations:
            listed = " and ".join(f"{state} at {when:%H:%M:%S}" for when, state in operations)
            summary.append(f"EMS logged breaker {feeder} {listed}.")
        else:
            summary.append(f"EMS has no open or close entry for breaker {feeder}.")
    trip = "issued a trip" if facts.tripped else "did not issue a trip"
    summary.append(f"The relay recorded a {event.event_type} event and {trip}.")
    if soc_entry:
        summary.append(f'SOC entry: "{soc_entry}"')
    show_html(f"<h1>{escape(f'Feeder {feeder} event')}</h1>"
              f'<p class="muted">{escape(". ".join(details))}.</p>'
              f'<p class="summary">{escape(" ".join(summary))}</p>')


def show_key_facts(facts):
    tiles = [
        ("Fault type", facts.fault_type, "Reported by the relay"),
        ("Highest phase current", f"{facts.highest_fundamental:,.0f} A",
         f"{facts.highest_phase} fundamental. 1-cycle RMS {facts.highest_one_cycle:,.0f} A"),
        ("Relay trip", facts.trip_text, facts.trip_detail),
        ("Breaker open contact (52A)", facts.breaker_text, facts.breaker_detail),
    ]
    show_html('<div class="tiles">' + "".join(
        f'<div class="tile"><span>{escape(title)}</span><b>{escape(value)}</b>'
        f"<span>{escape(detail)}</span></div>" for title, value, detail in tiles) + "</div>")


def relay_chart(event, channel):
    """Waveforms, RMS and relay bits on one shared time axis."""
    t, n = event.time_ms, event.samples_per_cycle
    figure = go.Figure()

    for name in reversed(CHANNEL_COLORS):   # phases are drawn on top of IG
        figure.add_scatter(x=t, y=calc.waveform(event.currents[name]), name=name, yaxis="y",
                           line=dict(color=CHANNEL_COLORS[name], width=1.8),
                           hovertemplate="%{y:,.0f} A")

    color = CHANNEL_COLORS[channel]
    figure.add_scatter(x=t, y=calc.fundamental_rms(event.currents[channel], n), yaxis="y2",
                       name=f"{channel} fundamental RMS", showlegend=False,
                       line=dict(color=color, width=2.4), hovertemplate="%{y:,.0f} A")
    figure.add_scatter(x=t, y=calc.one_cycle_rms(event.currents[channel], n), yaxis="y2",
                       name=f"{channel} 1-cycle RMS", showlegend=False,
                       line=dict(color=color, width=2, dash="dash"), hovertemplate="%{y:,.0f} A")

    shown = [bit for bit in calc.SHOWN_BITS if bit in event.bits]
    for row, bit in enumerate(shown):
        level = np.where(event.bits[bit] == 1, float(row), np.nan)   # a bar only while the bit is on
        figure.add_scatter(x=t, y=level, yaxis="y3", mode="lines", showlegend=False,
                           line=dict(color=SOURCE_COLORS["Relay"], width=11), hoverinfo="skip")
    on_text = [", ".join(b for b in shown if event.bits[b][i]) or "none" for i in range(len(t))]
    figure.add_scatter(x=t, y=np.zeros(len(t)), yaxis="y3", name="Bits on", showlegend=False,
                       mode="lines", line=dict(color="rgba(0,0,0,0)"),
                       customdata=on_text, hovertemplate="%{customdata}")

    peak = max(np.abs(calc.waveform(event.currents[c])).max() for c in CHANNEL_COLORS) * 1.08
    axis = dict(gridcolor=GRID, zerolinecolor=GRID, tickformat=",", fixedrange=True)
    figure.update_layout(
        height=600, margin=dict(l=60, r=15, t=60, b=40),
        plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", font=dict(color="#1b2430", size=13),
        hovermode="x unified", hoversubplots="axis",
        legend=dict(orientation="h", x=0, y=1.11, traceorder="reversed"),
        xaxis=dict(anchor="y3", title=dict(text="Milliseconds from trigger", font=dict(size=13)), dtick=40, gridcolor=GRID, zeroline=True,
                   zerolinecolor="#aab1bb", hoverformat=".1f", unifiedhovertitle=dict(text="%{x:.1f} ms"),
                   showspikes=True, spikemode="across", spikethickness=1, spikedash="dot",
                   spikecolor="#1b2430", range=[t[0], t[-1]]),
        yaxis=dict(domain=[0.64, 1], range=[-peak, peak], **axis),
        yaxis2=dict(domain=[0.30, 0.56], rangemode="tozero", **axis),
        yaxis3=dict(domain=[0, 0.23], range=[len(shown) - 0.5, -0.5], fixedrange=True,
                    tickvals=list(range(len(shown))), ticktext=shown, gridcolor=GRID, zeroline=False),
    )
    for text, y in (("Current waveform, A", 1.0),
                    (f"{channel} RMS, A: solid is fundamental, dashed is 1-cycle", 0.56),
                    ("Relay bits: a bar means the bit is on", 0.23)):
        figure.add_annotation(text=f"<b>{text}</b>", x=0, y=y, xref="paper", yref="paper",
                              xanchor="left", yanchor="bottom", showarrow=False, font=dict(size=13))
    return figure


def show_relay_record(event, facts):
    st.subheader("Relay record")
    channel = st.radio("RMS chart", list(CHANNEL_COLORS), horizontal=True,
                       index=list(CHANNEL_COLORS).index(facts.highest_phase))
    st.plotly_chart(relay_chart(event, channel), width="stretch", theme=None,
                    config={"displaylogo": False, "displayModeBar": False})
    st.caption("Move over the chart to read values.")
    missing = [bit for bit in calc.SHOWN_BITS if bit not in event.bits]
    if missing:
        st.caption("Not in this relay file: " + ", ".join(missing) + ".")


def show_timeline(event, hours, ems, soc):
    st.subheader("Timeline")
    entries = logs.build_timeline(event, hours, ems, soc)
    show_date = logs.spans_several_days(entries)
    rows = "".join(
        f'<tr><td class="time">{entry.clock_text(show_date)}</td>'
        f'<td class="source"><i style="background:{SOURCE_COLORS[entry.source]}"></i>{entry.source}</td>'
        f"<td>{escape(entry.text)}</td></tr>" for entry in entries)
    show_html('<div class="scroll"><table><tr><th>Local time</th><th>Source</th><th>Entry</th></tr>'
              + rows + "</table></div>")


def show_settings(event):
    st.subheader("Relay settings")
    rows = "".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
                   for row in cev.settings_table(event.settings_text))
    show_html('<div class="scroll"><table><tr><th>Setting</th><th>Name in relay</th><th>Value</th>'
              "<th>Primary</th></tr>" + rows + "</table></div>")


# ---------- The page ----------

def pick_soc_entry(soc, devices):
    """Let the user choose the SOC entry for the summary. Starts on one that names the fault device."""
    if soc is None or soc.empty:
        return None
    remarks = soc["Log Remarks"].tolist()
    fault_names = [d.name for d in devices or [] if d.fault_here and d.name]
    start = next((i for i, text in enumerate(remarks) if any(n in text for n in fault_names)), 0)
    choice = st.sidebar.selectbox("SOC entry in the summary", range(len(remarks)), index=start,
                                  format_func=lambda i: f"{soc['Time'].iloc[i]}  {remarks[i]}")
    return remarks[choice]


def main():
    st.set_page_config(page_title="Feeder Event Viewer", layout="wide")
    files, feeder, station, hours = sidebar_inputs()

    if not files:
        st.title("Feeder Event Viewer")
        st.write("Shows what the relay, EMS and SOC records say about one feeder event. "
                 "Select **Load sample event**, or add your own files on the left.")
        return
    if "cev" not in files:
        st.warning("Add a relay event file (raw CEV) to see the event.")
        return
    if not feeder:
        st.warning("Enter the feeder number.")
        return
    try:
        event = cev.read_cev(files["cev"])
    except cev.CevError as error:
        st.error(str(error))
        return

    if event.bad_checksum_lines:
        lines = event.bad_checksum_lines
        listed = ", ".join(map(str, lines[:10])) + (" and more" if len(lines) > 10 else "")
        st.warning(f"The checksum is wrong on {len(lines)} line(s) of the CEV file: {listed}. "
                   "The file may be damaged or edited.")
    if not event.relay_model.startswith("SEL-351"):
        st.warning(f"This file is from {event.relay_model}. The current scaling and bit names "
                   "have only been checked on SEL-351A files.")
    ems = read_optional(files, "ems", logs.read_ems, feeder)
    soc = read_optional(files, "soc", logs.read_soc, feeder)
    devices = read_optional(files, "devices", logs.read_devices)

    facts = calc.key_facts(event)
    show_title(event, facts, feeder, station, hours, ems, soc, pick_soc_entry(soc, devices))
    show_key_facts(facts)
    if devices:
        st.subheader("One-line")
        # Streamlit strips inline <svg> tags, so the drawing goes in as an image.
        svg = b64encode(draw_oneline(station or "Station", devices).encode()).decode()
        show_html('<div class="scroll"><img class="oneline" alt="One-line diagram of the feeder" '
                  f'src="data:image/svg+xml;base64,{svg}"></div>'
                  '<p class="muted">Status is the last one reported in the logs. Not to scale.</p>')
    show_relay_record(event, facts)
    show_timeline(event, hours, ems, soc)
    show_settings(event)


main()
