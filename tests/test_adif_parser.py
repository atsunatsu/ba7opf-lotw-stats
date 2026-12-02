import unittest
from datetime import datetime, timezone

from src.lotw_stats import (
    GridRegionResolver,
    WAJA_DATA_PATH,
    WAPC_DATA_PATH,
    WaipaGridResolver,
    parse_adif,
    summarize_records,
    waipa_callsign_candidates,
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
        )
        self.assertEqual(stats["sat_dxcc"], 1)
        self.assertEqual(stats["sat_vucc"], 2)
        self.assertEqual(stats["sat_iota"], 1)
        self.assertEqual(stats["sat_qsos"], 1)
        self.assertEqual(stats["wapc"], 1)
        self.assertEqual(stats["waja"], 1)
        self.assertEqual(stats["waipa"], 1)
        self.assertEqual(stats["total_dxcc"], 4)
        self.assertEqual(stats["total_iota"], 1)
        self.assertEqual(stats["total_qsos"], 4)
        self.assertEqual(stats["generated_at_local"], "2026-12-02 18:00 CST")
        self.assertEqual(stats["waipa_provinces"], ["AC"])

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


    def test_wapc_and_waja_resolve_from_loTW_grids(self):
        wapc_resolver = GridRegionResolver(WAPC_DATA_PATH)
        waja_resolver = GridRegionResolver(WAJA_DATA_PATH)
        guangdong = wapc_resolver.region_by_code["GD"]
        tokyo = waja_resolver.region_by_code["10"]
        guangdong_grid = locator_from_coordinates(
            guangdong["label_lon"], guangdong["label_lat"]
        )
        tokyo_grid = locator_from_coordinates(
            tokyo["label_lon"], tokyo["label_lat"]
        )
        records = [
            {
                "STATION_CALLSIGN": "BA7OPF",
                "CALL": "BA1ABC",
                "QSO_DATE": "20261201",
                "TIME_ON": "123456",
                "BAND": "20M",
                "QSL_RCVD": "Y",
                "DXCC": "318",
                "GRIDSQUARE": guangdong_grid,
            },
            {
                "STATION_CALLSIGN": "BA7OPF",
                "CALL": "JA1ABC",
                "QSO_DATE": "20261201",
                "TIME_ON": "130000",
                "BAND": "20M",
                "QSL_RCVD": "Y",
                "DXCC": "339",
                "GRIDSQUARE": tokyo_grid,
            },
        ]
        stats = summarize_records(records, "BA7OPF")
        self.assertEqual(stats["wapc"], 1)
        self.assertEqual(stats["waja"], 1)

    def test_waipa_excludes_vhf_satellite_contacts(self):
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
        self.assertEqual(stats["waipa"], 0)

    def test_waipa_callsign_fallback_is_conservative(self):
        self.assertEqual(waipa_callsign_candidates("YB6A"), {"AC"})
        self.assertEqual(waipa_callsign_candidates("YB6A/P"), set())
        self.assertEqual(waipa_callsign_candidates("YB9U"), {"PA", "PP", "PS", "PT"})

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
