# BA7OPF LoTW Statistics

Automatically download LoTW-confirmed QSOs, calculate satellite and regional-award statistics, and publish a QRZ-ready badge.

## Badge contents

The generated badge contains exactly ten metrics in three sections:

### Satellite
- **SAT DXCC** — unique, non-deleted DXCC entities among confirmed satellite QSOs.
- **SAT VUCC** — unique four-character Maidenhead grids among confirmed satellite QSOs.
- **SAT IOTA** — unique IOTA references among confirmed satellite QSOs.
- **SAT QSOs** — unique confirmed QSOs marked with a satellite name or satellite propagation mode.

### Regional awards
- **WAPC** — confirmed Chinese provincial-level regions: 31 mainland province-level units plus Hong Kong, Macao and Taiwan.
- **WAJA** — confirmed Japanese prefectures, using LoTW STATE codes 01–47.
- **WAIPA** — confirmed Indonesian provinces, using the current 38-province Look4Sat boundary set.

### All bands
- **Total DXCC** — unique, non-deleted DXCC entities across all confirmed QSOs.
- **Total IOTA** — unique IOTA references across all confirmed QSOs.
- **Total QSOs** — unique LoTW-confirmed QSOs for the configured station callsign.

All numbers are LoTW-confirmed-contact counts, not a statement that ARRL/JARL/IIHG has granted an award or award credit. The WAIPA counter uses the current 38-province map in Look4Sat; the IIHG award page has historically listed 37 provinces, so do not interpret this counter as an official IIHG award result.

## Published files

- **docs/stats.png** — image for QRZ Biography.
- **docs/stats.svg** — scalable version of the badge.
- **docs/stats.json** — aggregate counts and region/grid identifiers.
- **docs/index.html** — public landing page.

Only aggregate counts and identifiers are published. The downloaded ADIF response is processed in memory and is never saved to the repository. Individual callsigns, QSO dates/times, frequencies and raw ADIF records are not published.

## One-time setup

1. Open **Settings → Secrets and variables → Actions**.
2. Add these **repository secrets**:
   - **LOTW_USERNAME** — your LoTW login name. It may not be the same as your primary callsign.
   - **LOTW_PASSWORD** — your LoTW password.
3. Add this **repository variable**:
   - **STATION_CALLSIGN** — BA7OPF
4. Open **Actions → Update LoTW statistics → Run workflow** for the first update.

Never put your LoTW password in a file, issue, commit, or chat message.

## Automatic updates

The workflow runs daily at **10:00 UTC (18:00 China Standard Time)**. GitHub may start scheduled workflows later than the exact cron time. You can also run the workflow manually.

## QRZ Biography

After the first successful workflow run, use this image URL:

https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png

If the QRZ editor accepts BBCode:

[img]https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png[/img]

The image is updated in place after each successful run.

## Counting and data limitations

- LoTW's QSL-detail response must contain the contacted station's DXCC, STATE, GRIDSQUARE/VUCC_GRIDS, IOTA and satellite metadata for the corresponding metric to be counted.
- Satellite QSOs are recognized when SAT_NAME is present or PROP_MODE is SAT/SATELLITE. If a satellite QSO was uploaded without either field, LoTW cannot reliably identify it as a satellite QSO.
- VUCC grids are reduced to four-character Maidenhead squares for the badge. This is a contact summary, not band-specific official VUCC award credit.
- WAPC uses LoTW STATE codes for China and DXCC entity IDs for Hong Kong, Macao and Taiwan.
- WAJA uses the Japanese prefecture number in LoTW STATE. If the other station did not provide it, the prefecture is not guessed from the callsign.
- WAIPA follows the IIHG HF-only rule: only records on 160M through 10M are eligible; VHF/UHF and satellite QSOs are excluded. Province resolution uses this precedence: LoTW STATE; precise six/eight-character grid location against the offline province polygons; an unambiguous province-specific IOTA group; a unique four-character grid intersection; and finally a unique non-portable IIHG callsign allocation. Ambiguous locations are not credited.
- WAIPA polygon data is adapted from the Look4Sat award map. Its underlying 38-province boundary dataset is attributed in data/README.md.

## Data source

The project uses the ARRL LoTW ADIF query service:

https://lotw.arrl.org/lotw-help/developer-query-qsos-qsls/

The query requests confirmed QSL records, QSL station details and own-station details. The script validates the ADIF record count before generating any public output.
