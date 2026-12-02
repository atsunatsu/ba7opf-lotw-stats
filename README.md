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
- **WAJA** — confirmed Japanese prefectures.
- **WAIPA** — confirmed Indonesian provinces. Only HF contacts (160M–10M) count, following the IIHG award's HF-only rule.

### All bands
- **Total DXCC** — unique, non-deleted DXCC entities across all confirmed QSOs.
- **Total IOTA** — unique IOTA references across all confirmed QSOs.
- **Total QSOs** — unique LoTW-confirmed QSOs for the configured station callsign.

All numbers are LoTW-confirmed-contact counts, not a statement that ARRL/JARL/IIHG has granted an award or award credit. The WAIPA counter uses the current 38-province map in Look4Sat; the IIHG award page has historically listed 37 provinces, so do not interpret this counter as an official IIHG award result.

## Regional location resolution

LoTW's QSL-detail response reports the contacted station's DXCC and, when supplied by that station, GRIDSQUARE, VUCC_GRIDS and IOTA. The LoTW STATE field is documented for US states and Canadian provinces; it should not be expected to contain Chinese province codes or Japanese prefecture numbers.

Therefore:
- **WAPC**: DXCC identifies China/Hong Kong/Macao/Taiwan. For mainland China, the contacted station's Maidenhead locator is intersected with the offline 34-region map.
- **WAJA**: the contacted station's Maidenhead locator is intersected with the offline 47-prefecture map.
- **WAIPA**: uses a valid province code if available, then precise locator polygons, a province-specific IOTA reference, a unique four-character locator intersection, and finally a unique non-portable IIHG callsign allocation.

For all polygon-based regional counts, ambiguous grid squares are not credited. If the other station did not upload a grid square, the region cannot be determined from LoTW and is not guessed. This can make the displayed regional totals lower than the true worked totals.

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

The workflow runs daily at **10:00 UTC (18:00 China Standard Time)**. It also refreshes the badge after code/configuration changes on main. GitHub may start scheduled workflows later than the exact cron time. You can also run the workflow manually.

## QRZ Biography

After the first successful workflow run, use this image URL:

https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png

If the QRZ editor accepts BBCode:

[img]https://raw.githubusercontent.com/atsunatsu/ba7opf-lotw-stats/main/docs/stats.png[/img]

The image is updated in place after each successful run.

## Counting and data limitations

- Satellite QSOs are recognized when SAT_NAME is present or PROP_MODE is SAT/SATELLITE. If a satellite QSO was uploaded without either field, LoTW cannot reliably identify it as a satellite QSO.
- VUCC grids are reduced to four-character Maidenhead squares for the badge. This is a contact summary, not band-specific official VUCC award credit.
- WAPC counts only the 34 region codes represented by the Look4Sat award map.
- WAJA counts the 47 prefecture codes represented by the Look4Sat award map.
- WAIPA uses the current 38-province Look4Sat boundary set. IIHG's published award rules have historically listed 37 provinces; the badge is a map-based contact count, not an official award-credit determination.
- WAIPA follows the IIHG HF-only band rule. VHF/UHF and satellite QSOs do not count toward WAIPA.
- The official LoTW QSL-detail response includes location fields only when the contacted station supplied them in its LoTW station location. Missing grid, IOTA or satellite metadata cannot be reconstructed.

## Data source and licensing

The project uses the ARRL LoTW ADIF query service:

https://lotw.arrl.org/lotw-help/developer-query-qsos-qsls/

The polygon and WAIPA resolver components are adapted from the Look4Sat project. See data/README.md and LICENSE for attribution and license information.
