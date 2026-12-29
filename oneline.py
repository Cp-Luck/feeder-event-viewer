"""Draw the feeder one-line diagram as SVG text."""
import re
from html import escape

INK = "#1b2430"
MUTED = "#5d6673"
FAULT_RED = "#c62f30"
WIDTH = 1000
LINE_Y = 62        # height of the main line
TAP_DEVICE_Y = 125
TAP_END_Y = 205


def draw_oneline(station, devices):
    """Station on the left, then the devices in order. Tap devices hang below the line."""
    has_tap = any(d.on_tap for d in devices)
    height = 265 if has_tap else 160
    step = (WIDTH - 150) / max(len(devices), 1)
    centers = [95 + step * (i + 0.5) for i in range(len(devices))]
    main_line = [x for x, d in zip(centers, devices) if not d.on_tap]
    line_end = max(main_line + centers[-1:], default=95) + 60

    parts = [
        _line(50, 26, 50, 98, 7),
        _text(50, 120, station, bold=True),
        _line(50, LINE_Y, line_end, LINE_Y, 3),
        f'<path d="M{line_end + 12:.1f} {LINE_Y}l-14 -7v14z" fill="{INK}"/>',
    ]
    for x, device in zip(centers, devices):
        parts += _draw_device(x, device)
    return (f'<svg viewBox="0 0 {WIDTH} {height}" width="1000" '
            f'font-family="Segoe UI, Arial, sans-serif" xmlns="http://www.w3.org/2000/svg">'
            + "".join(parts) + "</svg>")


def _draw_device(x, device):
    is_open = re.match(r"open|blown", device.status, re.IGNORECASE) is not None
    parts = []
    if device.on_tap:
        y = TAP_DEVICE_Y
        parts += [_circle(x, LINE_Y, 4.5), _line(x, LINE_Y, x, TAP_END_Y, 3)]
        label_x, label_y, anchor = x + 36, y - 3, "start"
    else:
        y = LINE_Y
        label_x, label_y, anchor = x, y + 42, "middle"

    parts += SYMBOLS[device.type](x, y, is_open, device.on_tap)
    parts.append(_text(label_x, label_y, device.name, anchor, bold=True))
    parts.append(_text(label_x, label_y + 18, device.status, anchor, size=13, color=MUTED))
    if device.fault_here:
        parts += _fault_mark(x, TAP_END_Y if device.on_tap else 6)
    return parts


def _breaker(x, y, is_open, on_tap):
    fill = "#ffffff" if is_open else INK     # filled = closed, hollow = open
    return [f'<rect x="{x - 15:.1f}" y="{y - 15}" width="30" height="30" '
            f'fill="{fill}" stroke="{INK}" stroke-width="3"/>']


def _switch(x, y, is_open, on_tap):
    if on_tap:   # the line runs down, so the switch does too
        tip = x + 16 if is_open else x
        return [_line(x, y - 15, x, y + 15, 6, "#ffffff"), _line(x, y + 15, tip, y - 15, 3),
                _circle(x, y - 15, 5), _circle(x, y + 15, 5)]
    tip = y - 16 if is_open else y
    return [_line(x - 15, y, x + 15, y, 6, "#ffffff"), _line(x - 15, y, x + 15, tip, 3),
            _circle(x - 15, y, 5), _circle(x + 15, y, 5)]


def _fuse(x, y, is_open, on_tap):
    w, h = (18, 40) if on_tap else (40, 18)
    ends = (x, y - 20, x, y + 20) if on_tap else (x - 20, y, x + 20, y)
    return [f'<rect x="{x - w / 2:.1f}" y="{y - h / 2}" width="{w}" height="{h}" '
            f'fill="#ffffff" stroke="{INK}" stroke-width="2.5"/>', _line(*ends, 2)]


def _vista(x, y, is_open, on_tap):
    return [f'<rect x="{x - 27:.1f}" y="{y - 16}" width="54" height="32" rx="3" '
            f'fill="#ffffff" stroke="{INK}" stroke-width="2.5"/>',
            _text(x, y + 5, "VISTA", size=13, bold=True)]


SYMBOLS = {"breaker": _breaker, "switch": _switch, "fuse": _fuse, "vista": _vista}


def _fault_mark(x, y):
    return [f'<path d="M{x + 4:.1f} {y}l-13 22h11l-7 24 21 -31h-11l9 -15z" fill="{FAULT_RED}"/>',
            _text(x + 26, y + 22, "Fault location (SOC log)", "start", size=13.5, bold=True)]


def _line(x1, y1, x2, y2, width, color=INK):
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{width}"/>')


def _circle(x, y, radius):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{INK}"/>'


def _text(x, y, text, anchor="middle", size=14, bold=False, color=INK):
    weight = 600 if bold else 400
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}">{escape(text)}</text>')
