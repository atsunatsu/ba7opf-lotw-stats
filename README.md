# BA7OPF LoTW Statistics

Automatically download LoTW-confirmed QSOs, calculate satellite and regional-award statistics, and publish a QRZ-ready badge.

## Badge contents

The generated badge contains fifteen metrics in four sections:

### Satellite
- **SAT DXCC** — unique, non-deleted DXCC entities among confirmed satellite QSOs.
- **SAT VUCC** — unique four-character Maidenhead grids among confirmed satellite QSOs.
- **SAT IOTA** — unique IOTA references among confirmed satellite QSOs.
- **SAT QSOs** — unique confirmed QSOs marked with a satellite name or satellite propagation mode.

### Satellite regional awards
- **WAPC** — confirmed satellite contacts with Chinese provincial-level regions, Hong Kong, Macao and Taiwan; shown as worked/34.
- **WAJA** — confirmed satellite contacts with Japanese prefectures; shown as worked/47.
- **WAIPA** — confirmed satellite contacts with Indonesian provinces, resolved with the Look4Sat award logic; shown as worked/38.

All three regional award counters exclude terrestrial/HF non-satellite contacts. The denominators are the fixed Look4Sat award-map targets, not the operator's all-band totals.

### All bands
- **Total DXCC** — unique, non-deleted DXCC entities across all confirmed QSOs.
- **Total IOTA** — unique IOTA references across all confirmed QSOs.
- **Total QSOs** — unique LoTW-confirmed QSOs for the configured station callsign.

### QSOs by mode
- **SAT FM** and **SAT CW** — confirmed satellite QSOs using FM or CW respectively.
- **FM**, **CW**, **DIG** — confirmed non-satellite QSOs using FM, CW or digital data modes respectively.
- Digital QSOs use the LoTW DATA mode group when available, with MODE/SUBMODE/APP_LOTW_MODE fallbacks (e.g. FT8, FT4, RTTY). Digital voice is not automatically treated as data.
- Other modes, including SSB and satellite digital contacts, remain in the overall totals but not in these five tiles. The JSON includes an other_mode_qsos count so the five displayed categories plus that remainder equal total_qsos.

These are LoTW-confirmed contact summaries, not a statement that ARRL/JARL/IIHG has granted an award or award credit. WAIPA uses the 38-province boundary set in Look4Sat; the count represents mapped contact coverage, not official IIHG award approval.

## Regional award calculation

LoTW ADIF is the input data source. It is **not** treated as a ready-made regional-award result. The WAPC, WAJA and WAIPA counters follow the corresponding rules in Look4Sat's AwardCalculator.

- **WAPC**: classify the other station by DXCC entity. Mainland China requires a valid STATE province code; Hong Kong, Macao and Taiwan count as their own regions. No province is guessed from a callsign or grid.
- **WAJA**: the other station must be Japan and must provide a two-digit STATE prefecture code.
- **WAIPA**: use the same resolution sequence as Look4Sat:
  1. Confirm the Indonesian DXCC entity. If DXCC is missing, use Look4Sat's entity-level callsign-prefix fallback. An explicit non-Indonesian DXCC is rejected.
  2. Apply a user-confirmed manual province override for this QSO, if one is supplied.
  3. Use a valid Indonesian STATE province code.
  4. Check the contacted station's six/eight-character Maidenhead locators against the 38-province polygons. Border-crossing candidates remain ambiguous.
  5. Use a province-specific IOTA group when the precise-grid candidate set has at most one province, or when the IOTA province is among the precise-grid candidates.
  6. Check the contacted station's four-character GRIDSQUARE/VUCC_GRIDS (the Look4Sat worked-grid map keys), never the operator's own MY_* grids. A square is credited only when the polygon logic identifies one province.
  7. Use the IIHG callsign-allocation table only as a final fallback. Portable/special calls are excluded, overlapping allocations are not guessed, and a callsign never overrides a multi-province geographic result.

The implementation ports/adapts Look4Sat's AwardCalculator, WaipaGridResolver, WaipaIotaLookup and WaipaCallsignLookup. Duplicate rows for the same QSO are grouped using the same stable QSO fingerprint as Look4Sat; their opposite-station worked grids are combined before WAIPA resolution. An ambiguous or unresolvable QSO does not add a province.

The badge counts only satellite QSOs for all three regional awards. No independent HF-only filter is applied to WAIPA. The LoTW ADIF record supplies the QSO metadata; Look4Sat's resolver determines the province.

### Manual WAIPA assignments

Look4Sat supports manual province assignments for unresolved QSOs. LoTW ADIF does not contain those app-local decisions, so they cannot be inferred from the ADIF download. To carry them into this badge, provide a JSON object mapping the exact Look4Sat QSO fingerprint to a province code as the optional repository secret WAIPA_MANUAL_OVERRIDES_JSON. If this secret is absent, the badge uses automatic resolution only.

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
   - **WAIPA_MANUAL_OVERRIDES_JSON** — optional; only needed if you want to import manual province assignments from Look4Sat.
3. Add this **repository variable**:
   - **STATION_CALLSIGN** — BA7OPF
4. Open **Actions → Update LoTW statistics → Run workflow** for the first update.

Never put your LoTW password or private account data in a file, issue, commit, or chat message.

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
- WAPC and WAJA require the relevant STATE data, as in Look4Sat. Missing province/prefecture metadata is not guessed from the grid or callsign.
- WAIPA uses the contacted station's locator/IOTA metadata, never the operator's own MY_* location. If LoTW did not return those fields, some contacts may remain unresolved.
- The WAIPA boundary map contains 38 provinces. This is the map-based Look4Sat counter, not an official IIHG award-credit determination.
- A manually assigned WAIPA province is not present in LoTW ADIF. It must be supplied separately through the optional secret described above.

## Data source and licensing

The project uses the ARRL LoTW ADIF query service:

https://lotw.arrl.org/lotw-help/developer-query-qsos-qsls/

WAIPA polygons and resolver logic are adapted from Look4Sat. See data/README.md and LICENSE for attribution and license information.

WAIPA diagnostics in docs/stats.json retain aggregate all-band per-province and unresolved Indonesian QSO counts, plus satellite-only counts for comparison. The badge and top-level regional lists/counts use satellite contacts only. No individual contact records are published.
