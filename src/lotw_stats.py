#!/usr/bin/env python3
"""Build a public LoTW statistics badge without storing raw ADIF."""

from __future__ import annotations

import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from PIL import Image, ImageDraw, ImageFont

LOTW_REPORT_URL = "https://lotw.arrl.org/lotwuser/lotwreport.adi"
OUTPUT_DIR = Path("docs")
WAIPA_DATA_PATH = Path("data/waipa_provinces.json")

GRID_PREFIX = re.compile(r"^[A-R]{2}[0-9]{2}$")
GRID_PATTERN = re.compile(r"^[A-R]{2}[0-9]{2}(?:[A-X]{2}(?:[0-9]{2})?)?$")
IOTA_PATTERN = re.compile(r"^[A-Z]{2}-[0-9]{3}$")

# LoTW DXCC entity identifiers, matching the award logic used by Look4Sat.
DXCC_CHINA = 318
DXCC_HONG_KONG = 321
DXCC_MACAO = 152
DXCC_TAIWAN = 386
DXCC_JAPAN = 339
DXCC_INDONESIA = 327

CN_STATES = {
    "AH", "BJ", "CQ", "FJ", "GD", "GS", "GX", "GZ", "HA", "HB", "HE",
    "HI", "HL", "HN", "JL", "JS", "JX", "LN", "NM", "NX", "QH", "SC",
    "SD", "SH", "SN", "SX", "TJ", "XJ", "XZ", "YN", "ZJ",
}
ID_PROVINCES = {
    "AC", "BA", "BB", "BE", "BT", "GO", "JA", "JB", "JI", "JK", "JT",
    "KB", "KI", "KR", "KS", "KT", "KU", "LA", "MA", "MU", "NB", "NT",
    "PA", "PB", "PD", "PP", "PS", "PT", "RI", "SA", "SB", "SG", "SN",
    "SR", "SS", "ST", "SU", "YO",
}

# Selected IOTA groups that unambiguously belong to one Indonesian province.
# This deliberately omits island groups spanning more than one province.
IOTA_TO_WAIPA = {
    "OC-177": "JK", "OC-186": "JT", "OC-197": "JI", "OC-217": "JI",
    "OC-250": "JI", "OC-144": "BB", "OC-204": "BE", "OC-075": "KR",
    "OC-106": "KR", "OC-107": "KR", "OC-108": "KR", "OC-109": "KR",
    "OC-122": "KR", "OC-215": "SB", "OC-161": "SU", "OC-270": "AC",
    "OC-252": "KB", "OC-269": "KB", "OC-268": "KS", "OC-208": "ST",
    "OC-213": "ST", "OC-209": "SA", "OC-210": "SA", "OC-219": "SG",
    "OC-070": "MA", "OC-157": "MA", "OC-221": "MA", "OC-224": "MA",
    "OC-246": "MA", "OC-249": "MA", "OC-271": "MA", "OC-272": "MA",
    "OC-273": "MA", "OC-274": "MA", "OC-076": "MU", "OC-145": "MU",
    "OC-222": "MU", "OC-022": "BA", "OC-150": "NB", "OC-151": "NT",
    "OC-241": "NT",
}

# IIHG's WAIPA callsign allocation table. Ambiguous and portable calls are
# deliberately not guessed. The allocation is a fallback after location data.
_WAIPA_RULES_TEXT = """
AC|6|BCDEFG|A-G AA-GZ ZA-ZG AAA-GZZ ZAA-ZGZ
BA|9|BCDEFG|A-F AA-FZ ZA-ZF AAA-FZZ ZAA-ZFZ
BB|4|EFG|F-L FA-LZ ZF-ZL FAA-LZZ ZFA-ZLZ
BE|4|BCDEFG|M-R MA-RZ ZM-ZR MAA-RZZ ZMA-ZRZ
BT|1|BCDEFG|R-Y RA-YZ ZR-ZZ RAA-YZZ ZRA-ZZZ
GO|8|EFG|Q-U QA-UZ ZQ-ZU QAA-UZZ ZQA-ZUZ
JA|4|BCDEFG|A-E ZA-ZE AAA-EZZ ZAA-ZEZ
JB|1|BCDEFG|A-Q AA-QZ ZA-ZQ AAA-PZZ ZAA-ZQZ
JI|3|BCDEFG|A-Z AA-ZZ AAA-ZZZ ZA-ZZ ZAA-ZZZ
JK|0|BCDEFG|A-Z AA-ZZ AAA-ZZZ ZA-ZZ ZAA-ZZZ
JT|2|BCDEFG|A-T AA-TZ ZA-ZT AAA-TZZ ZAA-ZTZ
KB|7|BCDEFG|A-G AA-GZ ZA-ZG AAA-GZZ ZAA-ZGZ
KI|7|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
KR|5|EFG|N-Y NA-YZ ZN-ZY NAA-YZZ ZNA-ZYZ
KS|7|BCDEFG|H-N HA-NZ ZH-ZN HAA-NZZ ZHA-ZNZ
KT|7|BCDEFG|O-T OA-TZ ZO-ZT OAA-TZZ ZOA-ZTZ
KU|7|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
LA|4|BCDEFG|S-Y SA-YZ ZS-ZZ SAA-YZZ ZSA-ZZZ
MA|8|BCD|V-Y VA-YZ ZV-ZY VAA-YZZ ZVA-ZYZ
MU|8|EFG|V-Y VA-YZ ZV-ZY VAA-YZZ ZVA-ZYZ
NB|9|BCDEFG|G-K GA-KZ ZG-ZK GAA-KZZ ZGA-ZKZ
NT|9|BCDEFG|L-P LA-PZ ZL-ZP LAA-PZZ ZLA-ZPZ
PA|9|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
PB|9|BCDEFG|Q-T QA-TZ ZQ-ZT QAA-TZZ ZQA-ZTZ
PP|9|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
PS|9|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
PT|9|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
RI|5|BCD|N-Y NA-YZ ZN-ZY NAA-YZZ ZNA-ZYZ
SA|8|BCD|Q-U QA-UZ ZQ-ZU QAA-UZZ ZQA-ZUZ
SB|5|BCDEFG|A-M AA-MZ ZA-ZM RAA-UZZ ZAA-ZMZ
SG|8|BCDEFG|I-L IA-LZ ZI-ZL IAA-LZZ ZIA-ZLZ
SN|8|BCD|A-H AA-HZ ZA-ZH AAA-HZZ ZAA-ZHZ
SR|8|EFG|A-H AA-HZ ZA-ZH AAA-HZZ ZAA-ZHZ
SS|4|BCD|F-L FA-LZ ZF-ZL FAA-LZZ ZFA-ZLZ
ST|8|BCDEFG|M-P MA-PZ ZM-ZP MAA-PZZ ZMA-ZPZ
SU|6|BCDEFG|H-Z HA-ZZ ZH-ZZ HAA-HZZ ZHA-ZZZ
YO|2|BCDEFG|U-Y UA-YZ ZU-ZZ UAA-YZZ ZUA-ZZZ
"""


def _parse_waipa_rules() -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    rules = []
    for line in _WAIPA_RULES_TEXT.strip().splitlines():
        code, digit, prefix_letters, ranges_text = line.split("|")
        ranges = []
        for item in ranges_text.split():
            first, last = item.split("-", 1)
            ranges.append((first, last))
        rules.append((code, digit, prefix_letters, ranges))
    return rules


WAIPA_CALLSIGN_RULES = _parse_waipa_rules()


def waipa_callsign_candidates(call: str) -> set[str]:
    normalized = call.strip().upper()
    if "/" in normalized or not 4 <= len(normalized) <= 7:
        return set()
    if (
        normalized[0] != "Y"
        or normalized[1] not in "BCDEFG"
        or normalized[2] not in "0123456789"
        or not normalized[3:].isalpha()
        or not normalized[3:].isascii()
    ):
        return set()

    prefix_letter, digit, suffix = normalized[1], normalized[2], normalized[3:]
    matches = {
        code
        for code, area, prefix_letters, ranges in WAIPA_CALLSIGN_RULES
        if digit == area
        and prefix_letter in prefix_letters
        and any(
            len(suffix) == len(first) and first <= suffix <= last
            for first, last in ranges
        )
    }
    # The published IIHG allocation table has no separate PD allocation.
    if "PB" in matches:
        matches.add("PD")
    return matches


def _read_adif_field(data: str, position: int) -> tuple[str, str, int]:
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
    """Parse an ADIF response into its header and QSO records."""
    eoh = re.search(r"<EOH\s*>", data, flags=re.IGNORECASE)
    if not eoh:
        raise ValueError(
            "LoTW did not return an ADIF response. Check the credentials and account."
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
        elif name != "EOH":
            current[name] = value

    if current:
        records.append(current)

    declared_count = header.get("APP_LOTW_NUMREC", "").strip()
    if declared_count.isdigit() and int(declared_count) != len(records):
        raise ValueError(
            "ADIF record count differs from LoTW's declared count; "
            "the update was stopped to avoid publishing incomplete statistics."
        )
    return header, records


def station_callsign_from_env() -> str:
    """Read the station callsign from the repository Actions variable."""
    station_call = os.environ.get("STATION_CALLSIGN", "").strip().upper()
    if not station_call:
        raise RuntimeError(
            "Missing repository variable: configure STATION_CALLSIGN with your LoTW station callsign."
        )
    return station_call


def display_timezone_from_env() -> str:
    """Read an IANA time-zone name; use UTC when the optional variable is absent."""
    timezone_name = os.environ.get("DISPLAY_TIMEZONE", "UTC").strip() or "UTC"
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise RuntimeError(
            f"Invalid DISPLAY_TIMEZONE '{timezone_name}'. Use an IANA time-zone name, such as UTC or Asia/Shanghai."
        ) from None
    return timezone_name


def download_confirmed_adif() -> str:
    """Download confirmed QSO/QSL records for the configured station callsign."""
    username = os.environ.get("LOTW_USERNAME", "").strip()
    password = os.environ.get("LOTW_PASSWORD", "")
    station_call = station_callsign_from_env()

    if not username or not password:
        raise RuntimeError(
            "Missing repository secrets: configure LOTW_USERNAME and LOTW_PASSWORD."
        )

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
            headers={"User-Agent": "LoTW-Statistics-Badge/1.0"},
            timeout=(20, 120),
        )
    except requests.RequestException:
        # Do not print the exception: the request URL contains the password.
        raise RuntimeError(
            "The HTTPS request to LoTW failed. Check connectivity and retry."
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


def _split_adif_list(value: str) -> list[str]:
    return [item.strip() for item in re.split(r"[,;\s]+", value or "") if item.strip()]


def _locators_from_fields(record: dict[str, str], fields: tuple[str, ...]) -> set[str]:
    locators: set[str] = set()
    for field in fields:
        for candidate in _split_adif_list(record.get(field, "").upper()):
            if GRID_PATTERN.fullmatch(candidate):
                locators.add(candidate)
    return locators


def locators_from_record(record: dict[str, str]) -> set[str]:
    """Look4Sat GridQso.theirFineGrids: full-precision opposite-station locators."""
    return _locators_from_fields(record, ("GRIDSQUARE", "VUCC_GRIDS"))


def my_locators_from_record(record: dict[str, str]) -> set[str]:
    """Look4Sat GridQso.myFineGrids: full-precision own-station locators."""
    return _locators_from_fields(record, ("MY_GRIDSQUARE", "MY_VUCC_GRIDS"))


def grids_from_record(record: dict[str, str]) -> set[str]:
    """Unique 4-character Maidenhead squares from the opposite station."""
    return {
        locator[:4]
        for locator in locators_from_record(record)
        if GRID_PREFIX.fullmatch(locator[:4])
    }


def my_grids_from_record(record: dict[str, str]) -> set[str]:
    """Look4Sat worked-grid keys: own-side locators reduced to 4 characters."""
    return {
        locator[:4]
        for locator in my_locators_from_record(record)
        if GRID_PREFIX.fullmatch(locator[:4])
    }


def iotas_from_record(record: dict[str, str]) -> set[str]:
    """Return valid IOTA references supplied for the other station."""
    return {
        candidate
        for candidate in _split_adif_list(record.get("IOTA", "").upper())
        if IOTA_PATTERN.fullmatch(candidate)
    }


def _decode_grid(grid: str) -> tuple[float, float, float, float, bool] | None:
    grid = grid.strip().upper()
    if not GRID_PATTERN.fullmatch(grid):
        return None
    lon = -180.0 + (ord(grid[0]) - ord("A")) * 20 + int(grid[2]) * 2
    lat = -90.0 + (ord(grid[1]) - ord("A")) * 10 + int(grid[3])
    if len(grid) == 4:
        return lon, lat, 2.0, 1.0, False
    lon += (ord(grid[4]) - ord("A")) / 12.0
    lat += (ord(grid[5]) - ord("A")) / 24.0
    if len(grid) == 6:
        return lon, lat, 1.0 / 12.0, 1.0 / 24.0, True
    lon += int(grid[6]) / 120.0
    lat += int(grid[7]) / 240.0
    return lon, lat, 1.0 / 120.0, 1.0 / 240.0, True


def _point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    if len(ring) < 3:
        return False
    j = len(ring) - 1
    for i, point in enumerate(ring):
        xi, yi = point
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat):
            crossing = (xj - xi) * (lat - yi) / (yj - yi) + xi
            if lon < crossing:
                inside = not inside
        j = i
    return inside


def _clip_polygon_to_cell(
    ring: list[list[float]],
    cell: tuple[float, float, float, float, bool],
) -> list[list[float]]:
    lon, lat, width, height, _ = cell
    clipped = [point[:] for point in ring]
    boundaries = (
        (0, lon, True),
        (0, lon + width, False),
        (1, lat, True),
        (1, lat + height, False),
    )
    for dimension, value, greater in boundaries:
        if len(clipped) < 3:
            return []

        def is_inside(point: list[float]) -> bool:
            return point[dimension] >= value if greater else point[dimension] <= value

        output: list[list[float]] = []
        previous = clipped[-1]
        previous_inside = is_inside(previous)
        for current in clipped:
            current_inside = is_inside(current)
            if previous_inside != current_inside:
                denominator = current[dimension] - previous[dimension]
                if denominator != 0:
                    t = (value - previous[dimension]) / denominator
                    output.append([
                        previous[0] + t * (current[0] - previous[0]),
                        previous[1] + t * (current[1] - previous[1]),
                    ])
            if current_inside:
                output.append(current)
            previous = current
            previous_inside = current_inside
        clipped = output
    return clipped if len(clipped) >= 3 else []


def _positive_polygon_overlap(
    ring: list[list[float]],
    cell: tuple[float, float, float, float, bool],
) -> bool:
    clipped = _clip_polygon_to_cell(ring, cell)
    if len(clipped) < 3:
        return False
    x0, y0 = clipped[0]
    twice_area = 0.0
    for index in range(1, len(clipped) - 1):
        ax, ay = clipped[index]
        bx, by = clipped[index + 1]
        twice_area += (ax - x0) * (by - y0) - (bx - x0) * (ay - y0)
    return abs(twice_area) > 1e-10


class GridRegionResolver:
    """Conservative offline resolver for one set of administrative polygons."""

    def __init__(self, path: Path):
        data = json.loads(path.read_text(encoding="utf-8"))
        self.regions = data["regions"]
        self.region_by_code = {region["code"]: region for region in self.regions}
        self.bounds = {}
        for region in self.regions:
            points = [point for ring in region["rings"] for point in ring]
            if not points:
                continue
            self.bounds[region["code"]] = (
                min(point[0] for point in points),
                max(point[0] for point in points),
                min(point[1] for point in points),
                max(point[1] for point in points),
            )
        self._province_cache: dict[str, str | None] = {}
        self._candidate_cache: dict[str, set[str]] = {}

    def candidate_provinces(self, grid: str) -> set[str]:
        normalized = grid.strip().upper()
        if normalized in self._candidate_cache:
            return self._candidate_cache[normalized]
        cell = _decode_grid(normalized)
        if cell is None:
            self._candidate_cache[normalized] = set()
            return set()
        lon, lat, width, height, _ = cell
        candidates = set()
        for region in self.regions:
            code = region["code"]
            min_lon, max_lon, min_lat, max_lat = self.bounds[code]
            if max_lon <= lon or min_lon >= lon + width:
                continue
            if max_lat <= lat or min_lat >= lat + height:
                continue
            if any(
                _positive_polygon_overlap(ring, cell)
                for ring in region["rings"]
            ):
                candidates.add(code)
        self._candidate_cache[normalized] = candidates
        return candidates

    def province(self, grid: str) -> str | None:
        normalized = grid.strip().upper()
        if normalized in self._province_cache:
            return self._province_cache[normalized]
        cell = _decode_grid(normalized)
        if cell is None:
            self._province_cache[normalized] = None
            return None

        lon, lat, width, height, precise = cell
        if not precise:
            matches = self.candidate_provinces(normalized)
            result = next(iter(matches)) if len(matches) == 1 else None
            self._province_cache[normalized] = result
            return result

        fractions = (0.1, 0.5, 0.9)
        hits: list[set[str]] = []
        for fy in fractions:
            for fx in fractions:
                x = lon + width * fx
                y = lat + height * fy
                hits.append({
                    region["code"]
                    for region in self.regions
                    if self.bounds[region["code"]][0] <= x <= self.bounds[region["code"]][1]
                    and self.bounds[region["code"]][2] <= y <= self.bounds[region["code"]][3]
                    and any(_point_in_ring(x, y, ring) for ring in region["rings"])
                })

        possible = set().union(*hits) if hits else set()
        if len(possible) != 1:
            result = None
        else:
            code = next(iter(possible))
            result = code if code in hits[4] or sum(code in hit for hit in hits) >= 3 else None

        self._province_cache[normalized] = result
        return result


class WaipaGridResolver(GridRegionResolver):
    """Look4Sat's 38-province Indonesian boundary resolver."""

    def __init__(self, path: Path = WAIPA_DATA_PATH):
        super().__init__(path)


def resolve_unique_region_from_grids(
    record: dict[str, str],
    resolver: GridRegionResolver,
) -> str | None:
    """Resolve one region only when the supplied Maidenhead locators are unambiguous."""
    locators = locators_from_record(record)
    fine_grids = sorted(grid for grid in locators if len(grid) in {6, 8})
    fine_matches = {
        match for grid in fine_grids
        if (match := resolver.province(grid)) is not None
    }
    fine_candidates = set().union(
        *(resolver.candidate_provinces(grid) for grid in fine_grids)
    ) if fine_grids else set()
    fine_candidates.update(fine_matches)

    if len(fine_candidates) <= 1 and len(fine_matches) == 1:
        return next(iter(fine_matches))
    if len(fine_candidates) > 1:
        return None

    coarse_grids = sorted({grid[:4] for grid in locators})
    coarse_matches = {
        match for grid in coarse_grids
        if (match := resolver.province(grid)) is not None
    }
    coarse_candidates = set().union(
        *(resolver.candidate_provinces(grid) for grid in coarse_grids)
    ) if coarse_grids else set()
    coarse_candidates.update(coarse_matches)

    if len(coarse_candidates) <= 1 and len(coarse_matches) == 1:
        return next(iter(coarse_matches))
    return None


def _waipa_qso_epoch_ms(record: dict[str, str]) -> int | None:
    """Convert ADIF QSO_DATE/TIME_ON to the UTC epoch used by GridQso.epochMs."""
    date_value = record.get("QSO_DATE", "").strip()
    time_value = record.get("TIME_ON", "").strip()
    if not re.fullmatch(r"\d{8}", date_value) or not re.fullmatch(r"(?:\d{4}|\d{6})", time_value):
        return None
    time_value = time_value.ljust(6, "0")
    try:
        instant = datetime.strptime(date_value + time_value, "%Y%m%d%H%M%S").replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return None
    return int(instant.timestamp() * 1000)


def waipa_qso_key(record: dict[str, str]) -> str | None:
    """Exact equivalent of AwardCalculator.waipaQsoKey(GridQso)."""
    epoch_ms = _waipa_qso_epoch_ms(record)
    if epoch_ms is None:
        return None
    values = (
        record.get("CALL", "").strip().upper(),
        str(epoch_ms),
        record.get("SAT_NAME", "").strip().upper(),
        record.get("MODE", "").strip().upper(),
        record.get("BAND", "").strip().upper(),
        record.get("BAND_RX", "").strip().upper(),
    )
    return "|".join(f"{len(value)}:{value}" for value in values)


def load_waipa_manual_overrides() -> dict[str, str]:
    """Read optional Look4Sat-style QSO-key -> province overrides from a secret."""
    raw = os.environ.get("WAIPA_MANUAL_OVERRIDES_JSON", "").strip()
    if not raw:
        return {}
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("WAIPA_MANUAL_OVERRIDES_JSON must be a JSON object.")
    overrides = {}
    for key, value in payload.items():
        province = str(value).strip().upper()
        if province in ID_PROVINCES:
            overrides[str(key)] = province
    return overrides


def _is_indonesian_qso(record: dict[str, str]) -> bool:
    raw_dxcc = record.get("DXCC", "").strip()
    try:
        dxcc = int(raw_dxcc) if raw_dxcc else None
    except ValueError:
        dxcc = None
    # Look4Sat rejects an explicit non-Indonesian DXCC, then uses entityOf()
    # (including callsign-prefix fallback) when DXCC is absent.
    if dxcc is not None and dxcc != DXCC_INDONESIA:
        return False
    return _entity_of(record) == "INDONESIA"


def _first_iota(record: dict[str, str]) -> str | None:
    values = _split_adif_list(record.get("IOTA", "").upper())
    return next((value for value in values if IOTA_PATTERN.fullmatch(value)), None)


def resolve_waipa_province(
    record: dict[str, str],
    resolver: WaipaGridResolver,
    worked_grids: set[str] | None = None,
    manual_overrides: dict[str, str] | None = None,
) -> str | None:
    """Port of Look4Sat AwardCalculator.resolveWaipaProvince()."""
    if not _is_indonesian_qso(record):
        return None

    overrides = manual_overrides or {}
    qso_key = waipa_qso_key(record)
    manual = overrides.get(qso_key or "", "").strip().upper()
    if manual in ID_PROVINCES:
        return manual

    state = record.get("STATE", "").split(" // ", 1)[0].strip().upper()
    if state.startswith("ID-"):
        state = state[3:]
    if state in ID_PROVINCES:
        return state

    # Look4Sat uses only the contacted station's 6/8-character locators here.
    fine_grids = sorted(
        grid for grid in locators_from_record(record) if len(grid) in {6, 8}
    )
    fine_matches = {
        match for grid in fine_grids
        if (match := resolver.province(grid)) in ID_PROVINCES
    }
    fine_candidates = set().union(
        *(resolver.candidate_provinces(grid) for grid in fine_grids)
    ) if fine_grids else set()
    fine_candidates.update(fine_matches)

    # Look4Sat returns a unique fine-grid province BEFORE IOTA or coarse grids.
    if len(fine_candidates) <= 1 and len(fine_matches) == 1:
        return next(iter(fine_matches))

    iota = _first_iota(record)
    iota_province = IOTA_TO_WAIPA.get(iota or "")
    if iota_province and (len(fine_candidates) <= 1 or iota_province in fine_candidates):
        return iota_province

    if len(fine_candidates) > 1:
        geographic_candidates = fine_candidates
    else:
        # Look4Sat's worked-grid map is keyed by the OTHER station's grids.
        # Never use MY_GRIDSQUARE/MY_VUCC_GRIDS to locate the other station.
        coarse_grids = {
            grid[:4] for grid in locators_from_record(record)
        } | set(worked_grids or ())
        coarse_grids = {
            grid.strip().upper()[:4] for grid in coarse_grids
            if GRID_PREFIX.fullmatch(grid.strip().upper()[:4])
        }
        coarse_matches = {
            match for grid in sorted(coarse_grids)
            if (match := resolver.province(grid)) in ID_PROVINCES
        }
        coarse_candidates = set().union(
            *(resolver.candidate_provinces(grid) for grid in coarse_grids)
        ) if coarse_grids else set()
        coarse_candidates.update(coarse_matches)

        if len(coarse_candidates) <= 1 and len(coarse_matches) == 1:
            return next(iter(coarse_matches))
        geographic_candidates = coarse_candidates or fine_candidates

    callsign_candidates = waipa_callsign_candidates(record.get("CALL", ""))
    if len(geographic_candidates) > 1:
        # A callsign recommendation never overrides a multi-province location.
        return None
    return next(iter(callsign_candidates)) if len(callsign_candidates) == 1 else None


def _waipa_qso_groups(records: list[dict[str, str]]) -> list[tuple[dict[str, str], set[str]]]:
    """Group duplicate map rows by Look4Sat's stable QSO key and union contacted-station grids."""
    groups: dict[str, list[dict[str, str]]] = {}
    for index, record in enumerate(records):
        key = waipa_qso_key(record)
        if key is None:
            # Records lacking valid UTC date/time cannot share a Look4Sat key.
            key = f"unkeyed:{index}"
        groups.setdefault(key, []).append(record)

    result = []
    for group in groups.values():
        merged = dict(group[0])
        their_locators: set[str] = set()
        worked_grids: set[str] = set()
        for record in group:
            their_locators.update(locators_from_record(record))
            worked_grids.update(grids_from_record(record))
            for field in ("DXCC", "STATE", "CALL", "IOTA", "SAT_NAME", "MODE", "BAND", "BAND_RX"):
                if not merged.get(field, "").strip() and record.get(field, "").strip():
                    merged[field] = record[field]
        merged["GRIDSQUARE"] = ",".join(sorted(their_locators))
        merged["VUCC_GRIDS"] = ""
        result.append((merged, worked_grids))
    return result


def _record_key(record: dict[str, str]) -> tuple[str, ...]:
    fields = (
        "STATION_CALLSIGN", "APP_LOTW_OWNCALL", "CALL", "QSO_DATE",
        "TIME_ON", "BAND", "BAND_RX", "MODE", "SAT_NAME",
    )
    return tuple(record.get(field, "").strip().upper() for field in fields)


def _is_satellite(record: dict[str, str]) -> bool:
    sat_name = record.get("SAT_NAME", "").strip()
    prop_mode = record.get("PROP_MODE", "").strip().upper()
    return bool(sat_name) or prop_mode in {"SAT", "SATELLITE"}


# Fallback for ADIF producers which omit LoTW's mode-group field.
_DIGITAL_MODES = frozenset({
    "DATA", "DIG", "DIGI", "DIGITAL", "FT8", "FT4", "FT2", "FST4", "FST4W",
    "JT4", "JT6M", "JT9", "JT44", "JT65", "JTMS", "Q65", "JS8", "MSK144",
    "RTTY", "RTTYM", "PSK", "PSK31", "PSK63", "PSK125", "MFSK",
    "FSK441", "FSK31", "FSK", "OLIVIA", "CONTESTI", "HELL", "DOMINO",
    "THOR", "THROB", "PKT", "PACKET", "ARDOP", "VARA", "WINMOR", "PACTOR",
    "AMTOR", "AMTORFEC", "CLOVER", "MT63", "ROS", "WSPR", "ISCAT",
    "HFSK", "SSTV", "FAX", "OPERA",
})


def _mode_category(record: dict[str, str]) -> str | None:
    modes = {record.get(field, "").strip().upper()
             for field in ("MODE", "SUBMODE", "APP_LOTW_MODE")}
    group = record.get("APP_LOTW_MODEGROUP", "").strip().upper()
    if group == "DATA":
        return "DIG"
    if "CW" in modes or group == "CW":
        return "CW"
    if "FM" in modes:
        return "FM"
    if group == "PHONE" or modes & {"DIGITALVOICE", "DMR", "DSTAR", "C4FM", "FREEDV", "M17"}:
        return None
    if modes & _DIGITAL_MODES:
        return "DIG"
    return None


def count_qso_modes(records: list[dict[str, str]]) -> dict[str, int]:
    """Five disjoint displayed categories plus an unshown remainder."""
    counts = dict.fromkeys(
        ("sat_fm_qsos", "sat_cw_qsos", "fm_qsos", "cw_qsos", "dig_qsos",
         "other_mode_qsos"), 0
    )
    for record in records:
        mode = _mode_category(record)
        if _is_satellite(record):
            key = {"FM": "sat_fm_qsos", "CW": "sat_cw_qsos"}.get(mode)
        else:
            key = {"FM": "fm_qsos", "CW": "cw_qsos", "DIG": "dig_qsos"}.get(mode)
        counts[key or "other_mode_qsos"] += 1
    return counts


def _dxcc_code(record: dict[str, str]) -> str | None:
    value = record.get("DXCC", "").strip()
    if not value.isdigit():
        return None
    if record.get("APP_LOTW_DXCC_ENTITY_STATUS", "").strip().upper() == "DELETED":
        return None
    return value


# Entity fallback follows Look4Sat AwardCalculator.prefixEntity().
_CN_PREFIXES = ("BA", "BD", "BG", "BH", "BI", "BY", "BJ", "BK", "BL", "BQ", "BR", "BS")
_TW_PREFIXES = ("BM", "BV", "BU", "BW", "BX", "BN", "BO", "BT", "BZ")
_JP_PREFIXES = tuple(f"J{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ") + (
    "7J", "7K", "7L", "7M", "7N"
)
_ID_ENTITY_PREFIXES = (
    "YB", "YC", "YD", "YE", "YF", "YG", "YH",
    *(f"7{letter}" for letter in "ABCDEFGHI"),
    *(f"8{letter}" for letter in "ABCDEFGHI"),
)


def _prefix_entity(call: str) -> str:
    normalized = call.strip().upper().split("/", 1)[0]
    if any(normalized.startswith(prefix) for prefix in _CN_PREFIXES):
        return "CHINA"
    if normalized.startswith("VR"):
        return "HONG_KONG"
    if normalized.startswith("XX9"):
        return "MACAO"
    if any(normalized.startswith(prefix) for prefix in _TW_PREFIXES):
        return "TAIWAN"
    if any(normalized.startswith(prefix) for prefix in _JP_PREFIXES):
        return "JAPAN"
    if any(normalized.startswith(prefix) for prefix in _ID_ENTITY_PREFIXES):
        return "INDONESIA"
    return "OTHER"


def _entity_of(record: dict[str, str]) -> str:
    try:
        dxcc = int(record.get("DXCC", "").strip())
    except ValueError:
        dxcc = None
    known = {
        DXCC_CHINA: "CHINA",
        DXCC_HONG_KONG: "HONG_KONG",
        DXCC_MACAO: "MACAO",
        DXCC_TAIWAN: "TAIWAN",
        DXCC_JAPAN: "JAPAN",
        DXCC_INDONESIA: "INDONESIA",
    }
    return known.get(dxcc, _prefix_entity(record.get("CALL", "")))


def _wapc_region(record: dict[str, str]) -> str | None:
    entity = _entity_of(record)
    state = record.get("STATE", "").split(" // ", 1)[0].strip().upper()
    if entity == "CHINA":
        return state if state in CN_STATES else None
    if entity == "HONG_KONG":
        return "HK"
    if entity == "MACAO":
        return "MO"
    if entity == "TAIWAN":
        return "TW"
    return None


def _waja_prefecture(record: dict[str, str]) -> str | None:
    if _entity_of(record) != "JAPAN":
        return None
    state = record.get("STATE", "").split(" // ", 1)[0].strip()
    # Same two-digit STATE rule as Look4Sat's AwardCalculator.
    return state if re.fullmatch(r"[0-9]{2}", state) else None


def summarize_records(
    records: list[dict[str, str]],
    station_call: str,
    now: datetime | None = None,
    waipa_resolver: WaipaGridResolver | None = None,
    waipa_manual_overrides: dict[str, str] | None = None,
    display_timezone: str = "UTC",
) -> dict:
    """Calculate badge metrics from unique LoTW-confirmed QSOs."""
    unique_records: dict[tuple[str, ...], dict[str, str]] = {}
    eligible_records: list[dict[str, str]] = []
    for record in records:
        if record.get("QSL_RCVD", "Y").strip().upper() != "Y":
            continue
        own_call = (
            record.get("STATION_CALLSIGN", "")
            or record.get("APP_LOTW_OWNCALL", "")
        ).strip().upper()
        if own_call and station_call and own_call != station_call.upper():
            continue
        eligible_records.append(record)
        unique_records.setdefault(_record_key(record), record)

    confirmed = list(unique_records.values())
    satellite_records = [record for record in confirmed if _is_satellite(record)]

    total_dxcc = {
        code for record in confirmed
        if (code := _dxcc_code(record)) is not None
    }
    satellite_dxcc = {
        code for record in satellite_records
        if (code := _dxcc_code(record)) is not None
    }
    total_iota = set().union(*(iotas_from_record(r) for r in confirmed)) if confirmed else set()
    satellite_iota = (
        set().union(*(iotas_from_record(r) for r in satellite_records))
        if satellite_records else set()
    )
    satellite_grids = (
        set().union(*(grids_from_record(r) for r in satellite_records))
        if satellite_records else set()
    )

    # Regional awards use confirmed satellite QSOs only, as in Look4Sat.
    wapc_regions = {
        region for record in satellite_records
        if (region := _wapc_region(record)) is not None
    }
    waja_prefectures = {
        prefecture for record in satellite_records
        if (prefecture := _waja_prefecture(record)) is not None
    }

    resolver = waipa_resolver or WaipaGridResolver()
    manual_overrides = (
        waipa_manual_overrides
        if waipa_manual_overrides is not None
        else load_waipa_manual_overrides()
    )
    waipa_counts: dict[str, int] = {}
    waipa_sat_counts: dict[str, int] = {}
    waipa_indonesia_qsos = 0
    waipa_unresolved = 0
    waipa_sat_unresolved = 0
    for record, worked_grids in _waipa_qso_groups(eligible_records):
        if not _is_indonesian_qso(record):
            continue
        waipa_indonesia_qsos += 1
        province = resolve_waipa_province(record, resolver, worked_grids, manual_overrides)
        if province is None:
            waipa_unresolved += 1
            continue
        waipa_counts[province] = waipa_counts.get(province, 0) + 1

    # Filter before grouping so terrestrial metadata cannot influence SAT awards.
    for record, worked_grids in _waipa_qso_groups(
        [record for record in eligible_records if _is_satellite(record)]
    ):
        if not _is_indonesian_qso(record):
            continue
        province = resolve_waipa_province(record, resolver, worked_grids, manual_overrides)
        if province is None:
            waipa_sat_unresolved += 1
            continue
        waipa_sat_counts[province] = waipa_sat_counts.get(province, 0) + 1
    waipa_provinces = set(waipa_sat_counts)

    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_utc = now_utc.astimezone(timezone.utc)
    now_local = now_utc.astimezone(ZoneInfo(display_timezone))

    return {
        "station_callsign": station_call.upper(),
        "source": "LoTW",
        "generated_at_utc": now_utc.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "generated_at_local": now_local.strftime("%Y-%m-%d %H:%M CST"),
        "sat_dxcc": len(satellite_dxcc),
        "sat_vucc": len(satellite_grids),
        "sat_iota": len(satellite_iota),
        "sat_qsos": len(satellite_records),
        "wapc": len(wapc_regions),
        "waja": len(waja_prefectures),
        "waipa": len(waipa_provinces),
        "regional_award_scope": "SAT",
        "wapc_target": 34,
        "waja_target": 47,
        "waipa_target": 38,
        "total_dxcc": len(total_dxcc),
        "total_iota": len(total_iota),
        "total_qsos": len(confirmed),
        **count_qso_modes(confirmed),
        "sat_dxcc_entities": sorted(satellite_dxcc, key=int),
        "sat_vucc_grids": sorted(satellite_grids),
        "sat_iota_refs": sorted(satellite_iota),
        "wapc_regions": sorted(wapc_regions),
        "waja_prefectures": sorted(waja_prefectures),
        "waipa_provinces": sorted(waipa_provinces),
        "waipa_diagnostics": {
            "indonesian_qsos": waipa_indonesia_qsos,
            "unresolved_qsos": waipa_unresolved,
            "province_qso_counts": dict(sorted(waipa_counts.items())),
            "satellite_provinces": sorted(waipa_sat_counts),
            "satellite_province_qso_counts": dict(sorted(waipa_sat_counts.items())),
            "satellite_unresolved_qsos": waipa_sat_unresolved,
        },
        "dxcc_entities": sorted(total_dxcc, key=int),
        "iota_refs": sorted(total_iota),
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


def _metric_tiles(draw, metrics, left, top, columns, tile_width, tile_height, gap_x, gap_y):
    value_font = _font(36, bold=True)
    label_font = _font(15, bold=True)
    for index, (label, value) in enumerate(metrics):
        column = index % columns
        row = index // columns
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


def regional_award_metrics(stats: dict) -> list[tuple[str, str]]:
    """One source for the satellite award progress in both badge formats."""
    return [
        ("WAPC · CHINA", f"{stats['wapc']}/{stats['wapc_target']}"),
        ("WAJA · JAPAN", f"{stats['waja']}/{stats['waja_target']}"),
        ("WAIPA · INDONESIA", f"{stats['waipa']}/{stats['waipa_target']}"),
    ]


def qso_mode_metrics(stats: dict) -> list[tuple[str, int]]:
    return [
        ("SAT FM", stats["sat_fm_qsos"]),
        ("SAT CW", stats["sat_cw_qsos"]),
        ("FM", stats["fm_qsos"]),
        ("CW", stats["cw_qsos"]),
        ("DIG", stats["dig_qsos"]),
    ]


def render_png(stats: dict, path: Path) -> None:
    """Render a 15-metric QRZ badge."""
    width, height = 1200, 762
    image = Image.new("RGB", (width, height), (8, 15, 29))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (12, 12, width - 12, height - 12),
        radius=28,
        fill=(15, 27, 47),
        outline=(43, 65, 94),
        width=2,
    )

    draw.text((48, 32), stats["station_callsign"], font=_font(43, True), fill=(241, 247, 255))
    draw.text((50, 88), "AMATEUR RADIO · LoTW CONFIRMED", font=_font(17), fill=(129, 177, 224))
    draw.text((835, 43), "LAST UPDATED", font=_font(15, True), fill=(125, 149, 179))
    draw.text((835, 72), stats["generated_at_local"], font=_font(16), fill=(222, 232, 245))

    section_font = _font(16, True)
    draw.text((48, 122), "SATELLITE", font=section_font, fill=(242, 194, 105))
    sat_metrics = [
        ("SAT DXCC", stats["sat_dxcc"]),
        ("SAT VUCC", stats["sat_vucc"]),
        ("SAT IOTA", stats["sat_iota"]),
        ("SAT QSOs", stats["sat_qsos"]),
    ]
    _metric_tiles(draw, sat_metrics, 48, 151, 4, 268, 94, 16, 12)

    draw.text((48, 274), "SATELLITE REGIONAL AWARDS", font=section_font, fill=(242, 194, 105))
    regional_metrics = regional_award_metrics(stats)
    _metric_tiles(draw, regional_metrics, 48, 303, 3, 352, 94, 24, 12)

    draw.text((48, 426), "ALL BANDS", font=section_font, fill=(242, 194, 105))
    total_metrics = [
        ("TOTAL DXCC", stats["total_dxcc"]),
        ("TOTAL IOTA", stats["total_iota"]),
        ("TOTAL QSOs", stats["total_qsos"]),
    ]
    _metric_tiles(draw, total_metrics, 48, 455, 3, 352, 94, 24, 12)

    draw.text((48, 578), "QSOs BY MODE", font=section_font, fill=(242, 194, 105))
    _metric_tiles(draw, qso_mode_metrics(stats), 48, 607, 5, 208, 94, 16, 12)

    draw.text(
        (50, 724),
        "LoTW CONFIRMED ONLY · FM / CW / DIG EXCLUDE SATELLITE QSOs",
        font=_font(13),
        fill=(125, 149, 179),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def render_svg(stats: dict, path: Path) -> None:
    """Render the scalable SVG version of the 15-metric QRZ badge."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="762" viewBox="0 0 1200 762">',
        '<rect width="1200" height="762" rx="28" fill="#080f1d"/>',
        '<rect x="12" y="12" width="1176" height="738" rx="28" fill="#0f1b2f" stroke="#2b415e" stroke-width="2"/>',
        f'<text x="48" y="75" font-family="DejaVu Sans,Arial,sans-serif" font-size="43" font-weight="700" fill="#f1f7ff">{html.escape(stats["station_callsign"])}</text>',
        '<text x="50" y="105" font-family="DejaVu Sans,Arial,sans-serif" font-size="17" fill="#81b1e0">AMATEUR RADIO · LoTW CONFIRMED</text>',
        '<text x="835" y="58" font-family="DejaVu Sans,Arial,sans-serif" font-size="15" font-weight="700" fill="#7d95b3">LAST UPDATED</text>',
        f'<text x="835" y="87" font-family="DejaVu Sans,Arial,sans-serif" font-size="16" fill="#dee8f5">{html.escape(stats["generated_at_local"])}</text>',
    ]

    def add_section(title, metrics, left, top, columns, tile_width, tile_height, gap_x, gap_y):
        parts.append(
            f'<text x="48" y="{top - 9}" font-family="DejaVu Sans,Arial,sans-serif" font-size="16" font-weight="700" fill="#f2c269">{html.escape(title)}</text>'
        )
        for index, (label, value) in enumerate(metrics):
            column = index % columns
            row = index // columns
            x = left + column * (tile_width + gap_x)
            y = top + row * (tile_height + gap_y)
            parts.append(
                f'<rect x="{x}" y="{y}" width="{tile_width}" height="{tile_height}" rx="16" fill="#162740" stroke="#2b4260"/>'
            )
            parts.append(
                f'<text x="{x + 20}" y="{y + 49}" font-family="DejaVu Sans,Arial,sans-serif" font-size="36" font-weight="700" fill="#f7faff">{value}</text>'
            )
            parts.append(
                f'<text x="{x + 21}" y="{y + 77}" font-family="DejaVu Sans,Arial,sans-serif" font-size="15" font-weight="700" fill="#8eaecd">{html.escape(label)}</text>'
            )

    add_section(
        "SATELLITE",
        [("SAT DXCC", stats["sat_dxcc"]), ("SAT VUCC", stats["sat_vucc"]),
         ("SAT IOTA", stats["sat_iota"]), ("SAT QSOs", stats["sat_qsos"])],
        48, 151, 4, 268, 94, 16, 12,
    )
    add_section(
        "SATELLITE REGIONAL AWARDS",
        regional_award_metrics(stats),
        48, 303, 3, 352, 94, 24, 12,
    )
    add_section(
        "ALL BANDS",
        [("TOTAL DXCC", stats["total_dxcc"]), ("TOTAL IOTA", stats["total_iota"]),
         ("TOTAL QSOs", stats["total_qsos"])],
        48, 455, 3, 352, 94, 24, 12,
    )
    add_section(
        "QSOs BY MODE",
        qso_mode_metrics(stats),
        48, 607, 5, 208, 94, 16, 12,
    )
    parts.append(
        '<text x="50" y="737" font-family="DejaVu Sans,Arial,sans-serif" font-size="13" fill="#7d95b3">LoTW CONFIRMED ONLY · FM / CW / DIG EXCLUDE SATELLITE QSOs</text>'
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
    try:
        station_call = station_callsign_from_env()
        display_timezone = display_timezone_from_env()
        adif = download_confirmed_adif()
        header, records = parse_adif(adif)
        stats = summarize_records(
            records,
            station_call,
            display_timezone=display_timezone,
        )

        write_outputs(stats)
        print(
            f"Updated {station_call} LoTW badge: " 
            f"SAT DXCC/VUCC/IOTA/QSOs = {stats['sat_dxcc']}/"
            f"{stats['sat_vucc']}/{stats['sat_iota']}/{stats['sat_qsos']}; "
            f"WAPC/WAJA/WAIPA = {stats['wapc']}/{stats['waja']}/{stats['waipa']}; "
            f"total DXCC/IOTA/QSOs = {stats['total_dxcc']}/"
            f"{stats['total_iota']}/{stats['total_qsos']}."
        )
        if header.get("APP_LOTW_LASTQSL"):
            print(f"LoTW report latest-QSL marker: {header['APP_LOTW_LASTQSL']}")
        print("Raw ADIF and credentials were not written to disk.")
        return 0
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
