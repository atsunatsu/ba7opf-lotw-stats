import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from src.lotw_stats import (
    WaipaGridResolver,
    parse_adif,
    summarize_records,
    regional_award_metrics,
    qso_mode_metrics,
    render_png,
    render_svg,
    station_callsign_from_env,
    display_timezone_from_env,
    waipa_callsign_candidates,
    waipa_qso_key,
)


def locator_from_coordinates(lon, lat):
    lon += 180.0
    lat += 90.0
    field_lon = int(lon // 20)
    field_lat = int(lat // 10)
    lon_remainder = lon - field_lon * 20
    lat_remainder = lat - field_lat * 10
    square_lon = int(lon_remainder // 2)
    square_lat = int(lat_remainder)
    subsquare_lon = int(((lon_remainder - square_lon * 2) / 2) * 24)
    subsquare_lat = int((lat_remainder - square_lat) * 24)
    return (
        chr(ord("A") + field_lon)
        + chr(ord("A") + field_lat)
        + str(square_lon)
        + str(square_lat)
        + chr(ord("A") + min(23, subsquare_lon))
        + chr(ord("A") + min(23, subsquare_lat))
    )


def adif_field(name, value):
    value = str(value)
    return f"<{name}:{len(value)}>{value}"


def make_record(**fields):
    return "".join(adif_field(name, value) for name, value in fields.items()) + "<EOR>"


SAMPLE_ADIF = (
    adif_field("PROGRAMID", "LoTW")
    + adif_field("APP_LOTW_NUMREC", "4")
    + "<EOH>"
    + make_record(
        STATION_CALLSIGN="BA7OPF", CALL="W1AW", QSO_DATE="20261201",
        TIME_ON="123456", BAND="2M", BAND_RX="70CM", MODE="FM",
        QSL_RCVD="Y", QSLRDATE="20261202", DXCC="291",
        APP_LOTW_DXCC_ENTITY_STATUS="Current", GRIDSQUARE="FN31PR",
        VUCC_GRIDS="FN32AA", IOTA="NA-001", SAT_NAME="AO-7",
        PROP_MODE="SAT",
    )
    + make_record(
        STATION_CALLSIGN="BA7OPF", CALL="BA7XYZ", QSO_DATE="20261201",
        TIME_ON="130000", BAND="20M", MODE="CW", QSL_RCVD="Y",
        DXCC="318", STATE="GD", APP_LOTW_DXCC_ENTITY_STATUS="Current",
    )
    + make_record(
        STATION_CALLSIGN="BA7OPF", CALL="JA1ABC", QSO_DATE="20261201",
        TIME_ON="131000", BAND="20M", MODE="SSB", QSL_RCVD="Y",
        DXCC="339", STATE="13", APP_LOTW_DXCC_ENTITY_STATUS="Current",
    )
    + make_record(
        STATION_CALLSIGN="BA7OPF", CALL="YB6ABC", QSO_DATE="20261201",
        TIME_ON="132000", BAND="20M", MODE="SSB", QSL_RCVD="Y",
        DXCC="327", STATE="AC", APP_LOTW_DXCC_ENTITY_STATUS="Current",
    )
    + "<APP_LoTW_EOF>"
)


class AdifParserTests(unittest.TestCase):
    def test_parses_header_and_qsos(self):
        header, records = parse_adif(SAMPLE_ADIF)
        self.assertEqual(header["PROGRAMID"], "LoTW")
        self.assertEqual(header["APP_LOTW_NUMREC"], "4")
        self.assertEqual(len(records), 4)
        self.assertEqual(records[0]["SAT_NAME"], "AO-7")
        self.assertEqual(records[1]["STATE"], "GD")

    def test_calculates_all_ten_badge_metrics(self):
        _, records = parse_adif(SAMPLE_ADIF)
        stats = summarize_records(
            records,
            "BA7OPF",
            now=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
            waipa_resolver=WaipaGridResolver(),
            display_timezone="Asia/Shanghai",
        )
        self.assertEqual(stats["sat_dxcc"], 1)
        self.assertEqual(stats["sat_vucc"], 2)
        self.assertEqual(stats["sat_iota"], 1)
        self.assertEqual(stats["sat_qsos"], 1)
        self.assertEqual(stats["wapc"], 0)
        self.assertEqual(stats["waja"], 0)
        self.assertEqual(stats["waipa"], 0)
        self.assertEqual(stats["total_dxcc"], 4)
        self.assertEqual(stats["total_iota"], 1)
        self.assertEqual(stats["total_qsos"], 4)
        self.assertEqual(stats["generated_at_local"], "2026-12-02 18:00 CST")
        self.assertEqual(stats["waipa_provinces"], [])

    def test_station_callsign_is_required_and_normalized(self):
        with patch.dict(os.environ, {"STATION_CALLSIGN": " n0call "}, clear=True):
            self.assertEqual(station_callsign_from_env(), "N0CALL")
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "STATION_CALLSIGN"):
                station_callsign_from_env()

    def test_display_timezone_defaults_to_utc_and_accepts_iana_zone(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(display_timezone_from_env(), "UTC")
        with patch.dict(os.environ, {"DISPLAY_TIMEZONE": "America/New_York"}, clear=True):
            self.assertEqual(display_timezone_from_env(), "America/New_York")
        with patch.dict(os.environ, {"DISPLAY_TIMEZONE": "Not/A_Real_Zone"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "DISPLAY_TIMEZONE"):
                display_timezone_from_env()

    def test_filters_records_for_other_station_callsign(self):
        _, records = parse_adif(SAMPLE_ADIF)
        stats = summarize_records(records, "BA7OPF/P")
        self.assertEqual(stats["total_qsos"], 0)

    def test_excludes_deleted_entities_but_keeps_confirmed_qso_count(self):
        records = [{
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "TEST",
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "QSL_RCVD": "Y",
            "DXCC": "110",
            "APP_LOTW_DXCC_ENTITY_STATUS": "Deleted",
        }]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["total_qsos"], 1)
        self.assertEqual(stats["total_dxcc"], 0)

    def test_wapc_and_waja_follow_look4sat_state_rules(self):
        records = [
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "BA1ABC",
                "QSO_DATE": "20261201", "TIME_ON": "123456",
                "BAND": "2M", "PROP_MODE": "SAT", "QSL_RCVD": "Y", "DXCC": "318", "STATE": "GD",
            },
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "JA1ABC",
                "QSO_DATE": "20261201", "TIME_ON": "130000",
                "BAND": "2M", "PROP_MODE": "SAT", "QSL_RCVD": "Y", "DXCC": "339", "STATE": "13",
            },
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "BA2ABC",
                "QSO_DATE": "20261201", "TIME_ON": "131000",
                "BAND": "2M", "PROP_MODE": "SAT", "QSL_RCVD": "Y", "DXCC": "318",
                "GRIDSQUARE": "OL62AA",
            },
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "JA2ABC",
                "QSO_DATE": "20261201", "TIME_ON": "132000",
                "BAND": "2M", "PROP_MODE": "SAT", "QSL_RCVD": "Y", "DXCC": "339",
                "GRIDSQUARE": "PM95AA",
            },
        ]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["wapc"], 1)
        self.assertEqual(stats["waja"], 1)

    def test_waipa_uses_look4sat_state_even_on_satellite_band(self):
        records = [{
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "YB6ABC",
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "BAND": "2M",
            "QSL_RCVD": "Y",
            "DXCC": "327",
            "STATE": "AC",
            "SAT_NAME": "SO-50",
            "PROP_MODE": "SAT",
        }]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["sat_qsos"], 1)
        self.assertEqual(stats["waipa"], 1)

    def test_waipa_ignores_own_grid_when_other_grid_is_missing(self):
        resolver = WaipaGridResolver()
        central_sulawesi = resolver.region_by_code["ST"]
        locator = locator_from_coordinates(
            central_sulawesi["label_lon"], central_sulawesi["label_lat"]
        )
        records = [{
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "YB9U",  # Multiple IIHG allocations; the grid must resolve it.
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "BAND": "2M", "PROP_MODE": "SAT",
            "MODE": "SSB",
            "QSL_RCVD": "Y",
            "DXCC": "327",
            "MY_GRIDSQUARE": locator[:4],
        }]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["waipa"], 0)
        self.assertEqual(stats["waipa_provinces"], [])

    def test_waipa_iota_is_used_after_fine_grid_check(self):
        records = [{
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "YB9U",
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "BAND": "2M", "PROP_MODE": "SAT",
            "MODE": "SSB",
            "QSL_RCVD": "Y",
            "DXCC": "327",
            "IOTA": "OC-270",
        }]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["waipa_provinces"], ["AC"])

    def test_waipa_manual_override_uses_look4sat_qso_fingerprint(self):
        record = {
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "YB9U",
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "BAND": "2M", "PROP_MODE": "SAT",
            "MODE": "SSB",
            "QSL_RCVD": "Y",
            "DXCC": "327",
        }
        key = waipa_qso_key(record)
        self.assertIsNotNone(key)
        stats = summarize_records(
            [record],
            "BA7OPF",
            waipa_manual_overrides={key: "AC"},
        )
        self.assertEqual(stats["waipa_provinces"], ["AC"])

    def test_waipa_entity_fallback_uses_prefix_only_when_dxcc_is_missing(self):
        records = [
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "YB6ABC",
                "QSO_DATE": "20261201", "TIME_ON": "123456",
                "BAND": "2M", "PROP_MODE": "SAT", "MODE": "SSB", "QSL_RCVD": "Y",
            },
            {
                "STATION_CALLSIGN": "BA7OPF", "CALL": "YB6ABC",
                "QSO_DATE": "20261201", "TIME_ON": "130000",
                "BAND": "2M", "PROP_MODE": "SAT", "MODE": "SSB", "QSL_RCVD": "Y", "DXCC": "291",
            },
        ]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["waipa_provinces"], ["AC"])

    def test_waipa_combines_duplicate_qso_worked_grids_before_resolving(self):
        resolver = WaipaGridResolver()
        central_sulawesi = resolver.region_by_code["ST"]
        maluku = resolver.region_by_code["MA"]
        st_grid = locator_from_coordinates(
            central_sulawesi["label_lon"], central_sulawesi["label_lat"]
        )
        ma_grid = locator_from_coordinates(maluku["label_lon"], maluku["label_lat"])
        common = {
            "STATION_CALLSIGN": "BA7OPF",
            "CALL": "YB6A",  # Unique home allocation must not override two-region geography.
            "QSO_DATE": "20261201",
            "TIME_ON": "123456",
            "BAND": "2M", "PROP_MODE": "SAT",
            "MODE": "SSB",
            "QSL_RCVD": "Y",
            "DXCC": "327",
        }
        records = [
            {**common, "GRIDSQUARE": st_grid},
            {**common, "GRIDSQUARE": ma_grid},
        ]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["total_qsos"], 1)
        self.assertEqual(stats["waipa"], 0)

    def test_waipa_fine_grid_precedes_iota_and_coarse_grid(self):
        # Jakarta fine locator is unique; coarse OI33 crosses three provinces.
        record = {
            "CALL": "YB9U", "DXCC": "327", "GRIDSQUARE": "OI33KS",
            "IOTA": "OC-022", "QSL_RCVD": "Y", "PROP_MODE": "SAT",
            "QSO_DATE": "20261201", "TIME_ON": "123456", "BAND": "2M",
        }
        stats = summarize_records([record], "BA7OPF")
        self.assertEqual(stats["waipa_provinces"], ["JK"])
        self.assertEqual(stats["waipa_diagnostics"]["satellite_provinces"], ["JK"])

    def test_waipa_normalizes_lotw_state(self):
        record = {"CALL": "YB9U", "DXCC": "327", "STATE": "ID-AC // Aceh", "PROP_MODE": "SAT"}
        stats = summarize_records([record], "BA7OPF")
        self.assertEqual(stats["waipa_provinces"], ["AC"])

    def test_regional_awards_are_satellite_only_with_fixed_targets(self):
        common = {"STATION_CALLSIGN": "BA7OPF", "QSL_RCVD": "Y",
                  "QSO_DATE": "20261201", "TIME_ON": "123456"}
        records = [
            {**common, "CALL": "BA7ABC", "DXCC": "318", "STATE": "GD", "PROP_MODE": "SAT"},
            {**common, "CALL": "BA1ABC", "DXCC": "318", "STATE": "BJ", "BAND": "20M"},
            {**common, "CALL": "JA1ABC", "DXCC": "339", "STATE": "10", "SAT_NAME": "SO-50"},
            {**common, "CALL": "JA6ABC", "DXCC": "339", "STATE": "40", "BAND": "20M"},
            {**common, "CALL": "YB0ABC", "DXCC": "327", "STATE": "JK", "PROP_MODE": "SAT"},
            {**common, "CALL": "YB6ABC", "DXCC": "327", "STATE": "AC", "BAND": "20M"},
        ]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["wapc_regions"], ["GD"])
        self.assertEqual(stats["waja_prefectures"], ["10"])
        self.assertEqual(stats["waipa_provinces"], ["JK"])
        self.assertEqual(stats["waipa_diagnostics"]["province_qso_counts"], {"AC": 1, "JK": 1})
        self.assertEqual(stats["total_qsos"], 6)
        self.assertEqual(stats["sat_qsos"], 3)
        self.assertEqual(stats["regional_award_scope"], "SAT")
        self.assertEqual([value for _, value in regional_award_metrics(stats)],
                         ["1/34", "1/47", "1/38"])
        with TemporaryDirectory() as folder:
            svg = Path(folder) / "stats.svg"
            png = Path(folder) / "stats.png"
            render_svg(stats, svg)
            render_png(stats, png)
            content = svg.read_text(encoding="utf-8")
            for value in ("SATELLITE REGIONAL AWARDS", "1/34", "1/47", "1/38"):
                self.assertIn(value, content)
            self.assertGreater(png.stat().st_size, 0)

    def test_waipa_filters_satellite_before_grouping(self):
        common = {"CALL": "YB9U", "DXCC": "327", "QSL_RCVD": "Y",
                  "QSO_DATE": "20261201", "TIME_ON": "123456", "BAND": "2M"}
        stats = summarize_records([
            {**common, "STATE": "AC"},
            {**common, "PROP_MODE": "SAT", "GRIDSQUARE": "OI71OI"},
        ], "BA7OPF")
        self.assertEqual(stats["waipa_provinces"], ["BA"])

    def test_qso_mode_counts_are_disjoint_and_rendered(self):
        common = {"STATION_CALLSIGN": "BA7OPF", "QSL_RCVD": "Y",
                  "QSO_DATE": "20261201", "TIME_ON": "123456"}
        records = [
            {**common, "CALL": "A1AA", "MODE": "FM", "PROP_MODE": "SAT"},
            {**common, "CALL": "A2AA", "MODE": "CW", "SAT_NAME": "RS-44"},
            {**common, "CALL": "A3AA", "MODE": "FM"},
            {**common, "CALL": "A4AA", "APP_LOTW_MODEGROUP": "CW"},
            {**common, "CALL": "A5AA", "MODE": "MFSK", "SUBMODE": "FT4"},
            {**common, "CALL": "A6AA", "APP_LOTW_MODEGROUP": "DATA"},
            {**common, "CALL": "A7AA", "MODE": "FT8"},
            {**common, "CALL": "A8AA", "MODE": "SSB", "PROP_MODE": "SAT"},
            {**common, "CALL": "A9AA", "MODE": "SSB"},
            {**common, "CALL": "B1AA", "MODE": "FT8", "PROP_MODE": "SAT"},
            {**common, "CALL": "B2AA", "MODE": "DIGITALVOICE", "SUBMODE": "DMR"},
            {**common, "CALL": "B3AA", "MODE": "FM", "QSL_RCVD": "N"},
        ]
        records.append(dict(records[0]))
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(qso_mode_metrics(stats), [
            ("SAT FM", 1), ("SAT CW", 1), ("FM", 1), ("CW", 1), ("DIG", 3)])
        self.assertEqual(stats["sat_qsos"], 4)
        self.assertEqual(stats["total_qsos"], 11)
        self.assertEqual(stats["other_mode_qsos"], 4)
        with TemporaryDirectory() as folder:
            svg = Path(folder) / "stats.svg"
            png = Path(folder) / "stats.png"
            render_svg(stats, svg)
            render_png(stats, png)
            content = svg.read_text(encoding="utf-8")
            for label in ("QSOs BY MODE", "SAT FM", "SAT CW", "DIG"):
                self.assertIn(label, content)
            self.assertIn('viewBox="0 0 1200 762"', content)
            self.assertGreater(png.stat().st_size, 0)

    def test_waipa_callsign_fallback_is_conservative(self):
        self.assertEqual(waipa_callsign_candidates("YB6A"), {"AC"})
        self.assertEqual(waipa_callsign_candidates("YB6A/P"), set())
        self.assertEqual(waipa_callsign_candidates("YB9U"), {"PA", "PP", "PS", "PT"})
        self.assertEqual(waipa_callsign_candidates("YB9ZFZ"), {"BA"})

    def test_waipa_grid_resolver_matches_look4sat_grid_fixtures(self):
        resolver = WaipaGridResolver()
        self.assertEqual(resolver.province("OI33KS"), "JK")
        self.assertEqual(resolver.province("OI71OI"), "BA")
        self.assertEqual(resolver.province("OI52EE"), "YO")
        self.assertEqual(resolver.province("PI59PC"), "PD")
        self.assertEqual(resolver.province("PI79AD"), "PB")
        self.assertEqual(resolver.province("NJ75PN"), "AC")
        self.assertEqual(resolver.province("OI71OI42"), "BA")
        self.assertEqual(resolver.province("PI59PC55"), "PD")
        self.assertEqual(resolver.province("PI79AD55"), "PB")
        self.assertIsNone(resolver.province("PI59PCZZ"))
        self.assertIsNone(resolver.province("OI71"))
        self.assertEqual(resolver.province("PI59"), "PD")
        self.assertIsNone(resolver.province("PI79"))
        self.assertIsNone(resolver.province("OJ82"))
        self.assertIsNone(resolver.province("XXXX"))
        self.assertIsNone(resolver.province("OI71O"))
        self.assertIsNone(resolver.province("OI71ZZ"))
        self.assertEqual(resolver.province("oi71oi"), "BA")

    def test_waipa_boundary_asset_has_38_current_provinces(self):
        resolver = WaipaGridResolver()
        self.assertEqual(len(resolver.regions), 38)
        self.assertIn("PD", resolver.region_by_code)
        self.assertIn("PB", resolver.region_by_code)

    def test_rejects_non_adif_response(self):
        with self.assertRaises(ValueError):
            parse_adif("<html>login failed</html>")


if __name__ == "__main__":
    unittest.main()
