import unittest
from datetime import datetime, timezone

from src.lotw_stats import parse_adif, summarize_records


SAMPLE_ADIF = """<PROGRAMID:4>LoTW<APP_LOTW_NUMREC:1>2<EOH>
<STATION_CALLSIGN:6>BA7OPF<CALL:5>W1AW<QSO_DATE:8>20261201<TIME_ON:6>123456
<BAND:3>20M<MODE:2>CW<QSL_RCVD:1>Y<QSLRDATE:8>20261202
<DXCC:3>291<APP_LOTW_DXCC_ENTITY_STATUS:7>Current
<GRIDSQUARE:6>FN31PR<VUCC_GRIDS:9>FN31,FN32<IOTA:6>NA-001
<SAT_NAME:4>AO-7<PROP_MODE:3>SAT<EOR>
<STATION_CALLSIGN:6>BA7OPF<CALL:5>K1ABC<QSO_DATE:8>20261201<TIME_ON:6>130000
<BAND:3>40M<MODE:3>SSB<QSL_RCVD:1>Y<QSLRDATE:8>20261202
<DXCC:3>110<APP_LOTW_DXCC_ENTITY_STATUS:7>Deleted
<GRIDSQUARE:6>FN31AA<EOR>
<APP_LoTW_EOF>
"""


class AdifParserTests(unittest.TestCase):
    def test_parses_header_and_qsos(self):
        header, records = parse_adif(SAMPLE_ADIF)
        self.assertEqual(header["PROGRAMID"], "LoTW")
        self.assertEqual(header["APP_LOTW_NUMREC"], "2")
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["SAT_NAME"], "AO-7")
        self.assertEqual(records[1]["DXCC"], "110")

    def test_summarizes_confirmations_and_metadata(self):
        _, records = parse_adif(SAMPLE_ADIF)
        stats = summarize_records(
            records,
            "BA7OPF",
            now=datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(stats["confirmed_qsos"], 2)
        self.assertEqual(stats["dxcc_entities"], 1)
        self.assertEqual(stats["dxcc_entities_including_deleted"], 2)
        self.assertEqual(stats["vucc_grids"], 2)
        self.assertEqual(stats["iota_islands"], 1)
        self.assertEqual(stats["satellite_qsos"], 1)
        self.assertEqual(stats["satellite_count"], 1)
        self.assertEqual(stats["satellites"], ["AO-7"])
        self.assertEqual(stats["satellite_grids"], 2)
        self.assertEqual(stats["generated_at_local"], "2026-12-02 18:00 CST")

    def test_filters_other_station_callsigns(self):
        _, records = parse_adif(SAMPLE_ADIF)
        stats = summarize_records(records, "BA7OPF/P")
        self.assertEqual(stats["confirmed_qsos"], 0)

    def test_rejects_non_adif_response(self):
        with self.assertRaises(ValueError):
            parse_adif("<html>login failed</html>")


if __name__ == "__main__":
    unittest.main()
