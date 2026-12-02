#!/usr/bin/env python3
"""Build public BA7OPF LoTW statistics without storing the downloaded ADIF."""

from __future__ import annotations

import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

LOTW_REPORT_URL = "https://lotw.arrl.org/lotwuser/lotwreport.adi"
OUTPUT_DIR = Path("docs")
GRID_PREFIX = re.compile(r"^[A-R]{2}[0-9]{2}$")
IOTA_PATTERN = re.compile(r"^[A-Z]{2}-[0-9]{3}$")


def _read_adif_field(data: str, position: int) -> tuple[str, str, int]:
    """Read one ADIF field beginning at an opening angle bracket."""
    if position >= len(data) or data[position] != "<":
        raise ValueError("Invalid ADIF field boundary")

    tag_end = data.find(">", position + 1)
    if tag_end < 0:
        raise ValueError("Incomplete ADIF tag")

    descriptor = data[position + 1 : tag_end].strip()
    special = descriptor.upper()
    if special in {"EOH", "EOR", "APP_LOTW_EOF", "EOA"}:
        return special, "", tag_end + 1

    match = re.fullmatch(r"([^:]+):([0-9]+)(?::[^>]*)?", descriptor)
    if not match:
        raise ValueError("Malformed ADIF field descriptor")

    name = match.group(1).strip().upper()
    length = int(match.group(2))
    value_start = tag_end + 1
    value_end = value_start + length
    if value_end > len(data):
        raise ValueError("Truncated ADIF field value")

    return name, data[value_start:value_end], value_end


def parse_adif(data: str) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Parse a LoTW ADIF response into header fields and QSO records."""
    eoh = re.search(r"<EOH\s*>", data, flags=re.IGNORECASE)
    if not eoh:
        raise ValueError(
            "LoTW did not return an ADIF response. Check the LoTW credentials "
            "and account access; the response was not saved."
        )

    header: dict[str, str] = {}
    position = 0
    while position < eoh.start():
        if data[position] != "<":
            position += 1
            continue
        name, value, position = _read_adif_field(data, position)
        if name not in {"EOH", "EOR", "APP_LOTW_EOF", "EOA"}:
            header[name] = value

    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    position = eoh.end()

    while position < len(data):
        if data[position] != "<":
            position += 1
            continue

        name, value, position = _read_adif_field(data, position)
        if name == "EOR":
            if current:
                records.append(current)
                current = {}
        elif name in {"APP_LOTW_EOF", "EOA"}:
            if current:
                records.append(current)
            current = {}
            break
        elif name == "EOH":
            continue
        else:
            current[name] = value

    if current:
        records.append(current)

    declared_count = header.get("APP_LOTW_NUMREC", "").strip()
    if declared_count.isdigit() and int(declared_count) != len(records):
        raise ValueError(
            "The ADIF record count does not match LoTW's declared record count; "
            "the update was stopped to avoid publishing incomplete statistics."
        )

    return header, records


def download_confirmed_adif() -> str:
    """Download all available LoTW QSL records for the configured callsign."""
    username = os.environ.get("LOTW_USERNAME", "").strip()
    password = os.environ.get("LOTW_PASSWORD", "")
    station_call = os.environ.get("STATION_CALLSIGN", "BA7OPF").strip().upper()

    if not username or not password:
        raise RuntimeError(
            "Missing repository secrets: configure LOTW_USERNAME and LOTW_PASSWORD."
        )
    if not station_call:
        raise RuntimeError("STATION_CALLSIGN is empty.")

    params = {
        "login": username,
        "password": password,
        "qso_query": "1",
        "qso_qsl": "yes",
        "qso_qslsince": "1970-01-01",
        "qso_owncall": station_call,
        "qso_qsldetail": "yes",
        "qso_withown": "yes",
    }

    try:
        response = requests.get(
            LOTW_REPORT_URL,
            params=params,
            headers={"User-Agent": "BA7OPF-LoTW-Stats/1.0"},
            timeout=(20, 120),
        )
    except requests.RequestException:
        # Do not print the exception: request URLs contain the LoTW password.
        raise RuntimeError(
            "The HTTPS request to LoTW failed. Check connectivity and try again."
        ) from None

    if response.status_code != 200:
        raise RuntimeError(
            f"LoTW returned HTTP {response.status_code}; no statistics were published."
        )

    body = response.content.decode("utf-8-sig", errors="replace")
    if not re.search(r"<EOH\s*>", body, flags=re.IGNORECASE):
        raise RuntimeError(
            "LoTW did not return valid ADIF. Check the credentials and LoTW account."
        )

    return body


def grids_from_record(record: dict[str, str]) -> set[str]:
    """Return unique 4-character Maidenhead squares in LoTW detail fields."""
    grids: set[str] = set()
    for field in ("GRIDSQUARE", "VUCC_GRIDS"):
        raw = record.get(field, "").upper()
        for candidate in re.split(r"[,;\s]+", raw):
            candidate = candidate.strip()
            if len(candidate) >= 4 and GRID_PREFIX.fullmatch(candidate[:4]):
                grids.add(candidate[:4])
    return grids


def _qso_key(record: dict[str, str]) -> tuple[str, ...]:
    fields = (
        "STATION_CALLSIGN",
        "APP_LOTW_OWNCALL",
        "CALL",
        "QSO_DATE",
        "TIME_ON",
        "BAND",
        "MODE",
        "SAT_NAME",
    )
    return tuple(record.get(field, "").strip().upper() for field in fields)


def summarize_records(
    records: list[dict[str, str]],
    station_call: str,
    now: datetime | None = None,
) -> dict:
    """Calculate public aggregate metrics from LoTW-confirmed QSO records."""
    unique_records: dict[tuple[str, ...], dict[str, str]] = {}

    for record in records:
        if record.get("QSL_RCVD", "Y").strip().upper() != "Y":
            continue

        own_call = (
            record.get("STATION_CALLSIGN", "")
            or record.get("APP_LOTW_OWNCALL", "")
        ).strip().upper()
        if own_call and station_call and own_call != station_call.upper():
            continue

        unique_records.setdefault(_qso_key(record), record)

    confirmed = list(unique_records.values())
    dxcc_all: set[str] = set()
    dxcc_current: set[str] = set()
    grids: set[str] = set()
    iotas: set[str] = set()
    satellite_records: list[dict[str, str]] = []
    satellite_names: set[str] = set()
    satellite_grids: set[str] = set()
    qso_dates: list[str] = []
    qsl_dates: list[str] = []

    for record in confirmed:
        dxcc = record.get("DXCC", "").strip()
        if dxcc:
            dxcc_all.add(dxcc)
            if record.get("APP_LOTW_DXCC_ENTITY_STATUS", "").strip().upper() != "DELETED":
                dxcc_current.add(dxcc)

        grids.update(grids_from_record(record))

        iota = record.get("IOTA", "").strip().upper()
        if IOTA_PATTERN.fullmatch(iota):
            iotas.add(iota)

        sat_name = record.get("SAT_NAME", "").strip()
        prop_mode = record.get("PROP_MODE", "").strip().upper()
        is_satellite = bool(sat_name) or prop_mode in {"SAT", "SATELLITE"}
        if is_satellite:
            satellite_records.append(record)
            if sat_name:
                satellite_names.add(sat_name.upper())
            satellite_grids.update(grids_from_record(record))

        qso_date = record.get("QSO_DATE", "").strip()
        if re.fullmatch(r"[0-9]{8}", qso_date):
            qso_dates.append(qso_date)

        qsl_date = record.get("QSLRDATE", "").strip()
        if re.fullmatch(r"[0-9]{8}", qsl_date):
            qsl_dates.append(qsl_date)

    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_utc = now_utc.astimezone(timezone.utc)
    now_local = now_utc.astimezone(ZoneInfo("Asia/Shanghai"))

    return {
        "station_callsign": station_call.upper(),
        "source": "LoTW",
        "generated_at_utc": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "generated_at_local": now_local.strftime("%Y-%m-%d %H:%M CST"),
        "confirmed_qsos": len(confirmed),
        "dxcc_entities": len(dxcc_current),
        "dxcc_entities_including_deleted": len(dxcc_all),
        "vucc_grids": len(grids),
        "iota_islands": len(iotas),
        "satellite_qsos": len(satellite_records),
        "satellite_count": len(satellite_names),
        "satellites": sorted(satellite_names),
        "satellite_grids": len(satellite_grids),
        "first_qso_date": min(qso_dates) if qso_dates else None,
        "last_qso_date": max(qso_dates) if qso_dates else None,
        "last_qsl_date": max(qsl_dates) if qsl_dates else None,
    }


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        ]
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def render_png(stats: dict, path: Path) -> None:
    """Render the QRZ-ready PNG badge."""
    width, height = 1200, 430
    image = Image.new("RGB", (width, height), (8, 15, 29))
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle(
        (12, 12, width - 12, height - 12),
        radius=28,
        fill=(15, 27, 47),
        outline=(43, 65, 94),
        width=2,
    )

    title_font = _font(43, bold=True)
    subtitle_font = _font(17)
    updated_font = _font(16)
    value_font = _font(36, bold=True)
    label_font = _font(15, bold=True)
    footer_font = _font(14)

    draw.text((48, 34), stats["station_callsign"], font=title_font, fill=(241, 247, 255))
    draw.text(
        (50, 91),
        "LoTW CONFIRMED CONTACTS",
        font=subtitle_font,
        fill=(129, 177, 224),
    )
    draw.text((835, 47), "LAST UPDATED", font=label_font, fill=(125, 149, 179))
    draw.text((835, 76), stats["generated_at_local"], font=updated_font, fill=(222, 232, 245))

    metrics = [
        ("CONFIRMED QSOs", stats["confirmed_qsos"]),
        ("DXCC ENTITIES", stats["dxcc_entities"]),
        ("VUCC 4-CHAR GRIDS", stats["vucc_grids"]),
        ("IOTA ISLANDS", stats["iota_islands"]),
        ("SATELLITE QSOs", stats["satellite_qsos"]),
        ("SATELLITES", stats["satellite_count"]),
    ]

    left, top = 48, 139
    tile_width, tile_height, gap_x, gap_y = 352, 100, 24, 14
    for index, (label, value) in enumerate(metrics):
        column = index % 3
        row = index // 3
        x = left + column * (tile_width + gap_x)
        y = top + row * (tile_height + gap_y)

        draw.rounded_rectangle(
            (x, y, x + tile_width, y + tile_height),
            radius=16,
            fill=(22, 39, 64),
            outline=(43, 66, 96),
            width=1,
        )
        draw.text((x + 20, y + 10), str(value), font=value_font, fill=(247, 250, 255))
        draw.text((x + 21, y + 66), label, font=label_font, fill=(142, 174, 207))

    footer = (
        f"Satellite grids: {stats['satellite_grids']}    "
        "Source: LoTW confirmations only"
    )
    draw.text((50, 379), footer, font=footer_font, fill=(125, 149, 179))

    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def render_svg(stats: dict, path: Path) -> None:
    """Render a scalable SVG version of the badge."""
    metrics = [
        ("CONFIRMED QSOs", stats["confirmed_qsos"]),
        ("DXCC ENTITIES", stats["dxcc_entities"]),
        ("VUCC 4-CHAR GRIDS", stats["vucc_grids"]),
        ("IOTA ISLANDS", stats["iota_islands"]),
        ("SATELLITE QSOs", stats["satellite_qsos"]),
        ("SATELLITES", stats["satellite_count"]),
    ]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="430" viewBox="0 0 1200 430">',
        '<rect width="1200" height="430" rx="28" fill="#080f1d"/>',
        '<rect x="12" y="12" width="1176" height="406" rx="28" fill="#0f1b2f" stroke="#2b415e" stroke-width="2"/>',
        f'<text x="48" y="77" font-family="DejaVu Sans,Arial,sans-serif" font-size="43" font-weight="700" fill="#f1f7ff">{html.escape(stats["station_callsign"])}</text>',
        '<text x="50" y="108" font-family="DejaVu Sans,Arial,sans-serif" font-size="17" fill="#81b1e0">LoTW CONFIRMED CONTACTS</text>',
        '<text x="835" y="63" font-family="DejaVu Sans,Arial,sans-serif" font-size="15" font-weight="700" fill="#7d95b3">LAST UPDATED</text>',
        f'<text x="835" y="91" font-family="DejaVu Sans,Arial,sans-serif" font-size="16" fill="#dee8f5">{html.escape(stats["generated_at_local"])}</text>',
    ]

    left, top, tile_width, tile_height, gap_x, gap_y = 48, 139, 352, 100, 24, 14
    for index, (label, value) in enumerate(metrics):
        column = index % 3
        row = index // 3
        x = left + column * (tile_width + gap_x)
        y = top + row * (tile_height + gap_y)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{tile_width}" height="{tile_height}" rx="16" fill="#162740" stroke="#2b4260"/>'
        )
        parts.append(
            f'<text x="{x + 20}" y="{y + 49}" font-family="DejaVu Sans,Arial,sans-serif" font-size="36" font-weight="700" fill="#f7faff">{value}</text>'
        )
        parts.append(
            f'<text x="{x + 21}" y="{y + 79}" font-family="DejaVu Sans,Arial,sans-serif" font-size="15" font-weight="700" fill="#8eaecd">{html.escape(label)}</text>'
        )

    parts.append(
        f'<text x="50" y="394" font-family="DejaVu Sans,Arial,sans-serif" font-size="14" fill="#7d95b3">Satellite grids: {stats["satellite_grids"]}    Source: LoTW confirmations only</text>'
    )
    parts.append("</svg>")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")


def write_outputs(stats: dict) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    render_png(stats, OUTPUT_DIR / "stats.png")
    render_svg(stats, OUTPUT_DIR / "stats.svg")


def main() -> int:
    station_call = os.environ.get("STATION_CALLSIGN", "BA7OPF").strip().upper() or "BA7OPF"
    try:
        adif = download_confirmed_adif()
        header, records = parse_adif(adif)
        stats = summarize_records(records, station_call)

        if not records:
            print("LoTW returned no confirmed QSO records for this callsign.")

        write_outputs(stats)
        print(
            "Updated public statistics: "
            f"{stats['confirmed_qsos']} confirmed QSOs, "
            f"{stats['dxcc_entities']} DXCC entities, "
            f"{stats['vucc_grids']} VUCC grids, "
            f"{stats['iota_islands']} IOTA references, "
            f"{stats['satellite_qsos']} satellite QSOs."
        )
        if header.get("APP_LOTW_LASTQSL"):
            print(f"LoTW report latest-QSL marker: {header['APP_LOTW_LASTQSL']}")
        print("ADIF content and credentials were not written to disk.")
        return 0
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
