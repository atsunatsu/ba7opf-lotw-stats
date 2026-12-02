# BA7OPF LoTW Statistics

Automatically download confirmed QSOs from Logbook of The World (LoTW), calculate award-oriented statistics, and publish a QRZ-ready badge.

## Published files

- **docs/stats.png** — image for the QRZ biography.
- **docs/stats.svg** — scalable version of the badge.
- **docs/stats.json** — aggregate statistics for other integrations.
- **docs/index.html** — simple public landing page.

Only aggregate statistics are published. The downloaded ADIF response is processed in memory and is never saved to the repository.

## One-time setup

1. Open **Settings → Secrets and variables → Actions** in this repository.
2. Add these **repository secrets**:
   - **LOTW_USERNAME** — your LoTW login name. It is not necessarily your primary callsign.
   - **LOTW_PASSWORD** — your LoTW password.
3. Add this **repository variable**:
   - **STATION_CALLSIGN** — **BA7OPF**
4. Open **Actions → Update LoTW statistics → Run workflow** to perform the first update.

Do not put your LoTW password in a file, issue, commit, or chat message.

## Automatic updates

The workflow is scheduled for **10:00 UTC every day (18:00 China Standard Time)**. GitHub may start scheduled workflows a little later than the exact cron time. You can also run it manually from the Actions tab.

## QRZ biography

After the first successful workflow run, use this image URL:

https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png

For a QRZ biography that accepts BBCode, insert:

[img]https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png[/img]

The image is updated in place by each successful run.

## What the numbers mean

- **Confirmed QSOs**: LoTW records with QSL_RCVD=Y, filtered to the configured station callsign.
- **DXCC**: unique DXCC entity codes not marked as deleted by LoTW.
- **VUCC grids**: unique 4-character Maidenhead grid squares found in the other station's GRIDSQUARE and VUCC_GRIDS fields.
- **IOTA**: unique IOTA references supplied in the other station's LoTW station location.
- **Satellite QSOs**: confirmed records containing a satellite name or PROP_MODE=SAT.
- **Satellites**: unique satellite names present in LoTW records.
- **Satellite grids**: unique 4-character grids among the confirmed satellite QSOs.

LoTW only returns station-location details when the other station supplied valid details to LoTW. Satellite names are counted only when the uploaded QSO included the relevant satellite/propagation fields. Missing metadata cannot be reconstructed from a confirmation record.

This is a LoTW-confirmed-contact summary, not a complete count of every QSO in your local logbook and not an official award-credit statement.

## Data source and implementation

The project uses the official LoTW ADIF query service documented by the ARRL:

https://lotw.arrl.org/lotw-help/developer-query-qsos-qsls/

The query requests QSL records from 1970-01-01 onward, asks LoTW for QSL station details, and requests the logging station callsign. The script validates the ADIF response before generating output.

## Local test

Install dependencies with python -m pip install -r requirements.txt, then run:

- python -m unittest discover -s tests -v
- python src/lotw_stats.py (requires the three environment variables described above)
