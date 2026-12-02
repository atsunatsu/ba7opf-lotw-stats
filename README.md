# LoTW Statistics Badge

Generate a personal amateur-radio statistics badge from your **LoTW-confirmed QSOs**. Fork this repository, add your own LoTW credentials as GitHub Actions secrets, set your callsign, and the workflow will update your badge every day.

Each operator should use their **own fork**. Your credentials, statistics, and generated badge then remain separate from everyone else's.

## What the badge shows

The badge is generated as PNG and SVG, with an aggregate JSON file:

### Satellite
- **SAT DXCC** — unique, non-deleted DXCC entities among confirmed satellite QSOs.
- **SAT VUCC** — unique four-character Maidenhead grids among confirmed satellite QSOs.
- **SAT IOTA** — unique IOTA references among confirmed satellite QSOs.
- **SAT QSOs** — unique confirmed QSOs identified as satellite contacts.

### Satellite regional awards
- **WAPC** — worked regions / 34.
- **WAJA** — worked prefectures / 47.
- **WAIPA** — worked provinces / 38.

These three counters include satellite QSOs only. WAIPA uses the 38-province boundary data and resolution logic adapted from Look4Sat. They are contact-coverage summaries, not official award-credit claims.

### All bands
- **Total DXCC** — unique, non-deleted DXCC entities across all confirmed QSOs.
- **Total IOTA** — unique IOTA references across all confirmed QSOs.
- **Total QSOs** — unique LoTW-confirmed QSOs for the configured station callsign.

### QSOs by mode
- **SAT FM** and **SAT CW** — satellite QSOs using FM and CW.
- **FM**, **CW**, and **DIG** — non-satellite QSOs using FM, CW, and digital data modes.
- Digital mode uses LoTW's DATA mode group where available, with MODE/SUBMODE fallbacks such as FT8, FT4, and RTTY.
- Other modes (for example SSB and satellite digital contacts) remain in total QSO counts but are not included in these five mode tiles. Their number is available as `other_mode_qsos` in the JSON.

All counters are based on LoTW-confirmed records. They do not imply that ARRL, JARL, or IIHG has approved an award application.

## Quick start: set up your own badge

### 1. Fork this repository

Click **Fork** at the top of this GitHub page. Keep the fork public if you want to display the image on QRZ without authentication.

Use your fork for your own station. Do not put several operators' credentials into one fork.

> Important: a new fork initially copies the example `docs/stats.png`, `docs/stats.svg`, and `docs/stats.json` from the upstream repository. Run your first successful update before using the image URL, so your badge is replaced with your own statistics.

### 2. Enable GitHub Actions

In your fork:
1. Open the **Actions** tab and enable workflows if GitHub asks you to.
2. Open **Settings → Actions → General**.
3. Under **Workflow permissions**, select **Read and write permissions**, then save.

The workflow needs write access so it can commit the generated badge files to your fork.

### 3. Add your LoTW credentials as repository secrets

Open **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret name | Value |
|---|---|
| `LOTW_USERNAME` | Your LoTW login username (this may differ from your callsign). |
| `LOTW_PASSWORD` | Your LoTW password. |

Never put your LoTW password in source code, README files, issues, or commits.

### 4. Add your station settings as repository variables

Open **Settings → Secrets and variables → Actions → Variables → New repository variable** and add:

| Variable name | Required | Value |
|---|---:|---|
| `STATION_CALLSIGN` | Yes | The callsign used for your LoTW QSOs, for example `N0CALL`. |
| `DISPLAY_TIMEZONE` | No | An IANA time zone for the badge timestamp, for example `UTC`, `Asia/Shanghai`, or `America/New_York`. Defaults to UTC. |

The station callsign is not assumed from the LoTW username. Enter the callsign that should be queried from LoTW.

### 5. Run the first update

1. Open **Actions → Update LoTW statistics**.
2. Select **Run workflow** on the default branch.
3. Wait for the run to finish successfully.
4. Open `docs/stats.png` and confirm that the badge shows your callsign and statistics.

The workflow runs the unit tests before contacting LoTW. If credentials or configuration are missing, it stops without replacing the existing badge.

### Optional: import manual WAIPA assignments

If you maintain manual WAIPA province assignments in Look4Sat, they are not included in LoTW ADIF. You can optionally add the `WAIPA_MANUAL_OVERRIDES_JSON` repository secret containing a JSON object that maps Look4Sat QSO fingerprints to province codes. If you do not configure it, WAIPA uses automatic resolution only.

## Automatic updates

After setup, GitHub Actions downloads the latest LoTW confirmations and updates the badge **daily at 00:00 UTC**. GitHub may start scheduled workflows a little later than the scheduled time. You can also run the workflow manually at any time.

## Add the badge to QRZ

After your first successful update, replace `OWNER` and `REPOSITORY` with your GitHub username and fork name:

```html
<img src="https://raw.githubusercontent.com/OWNER/REPOSITORY/main/docs/stats.png"
     alt="Your callsign LoTW statistics"
     width="900">
```

Replace `main` with your fork's default branch name if it is different.

If your QRZ editor accepts BBCode:

```text
[img]https://raw.githubusercontent.com/OWNER/REPOSITORY/main/docs/stats.png[/img]
```

You can use the SVG instead by changing `stats.png` to `stats.svg`. The image URL stays the same; each successful update replaces the image in your fork.

## Files and privacy

- `docs/stats.png` — QRZ-ready badge.
- `docs/stats.svg` — scalable badge.
- `docs/stats.json` — aggregate counts and award/grid identifiers.
- `docs/index.html` — optional GitHub Pages landing page.

The workflow processes the downloaded ADIF response in memory. It does not commit the raw ADIF, individual QSO records, contacted callsigns, QSO dates/times, or frequencies. The public badge and JSON contain aggregate statistics and the configured station callsign. Anyone using a public fork should assume those aggregate results are public.

Your LoTW credentials are stored as GitHub Actions repository secrets and are not included in the repository. Each fork owner must enter their own credentials.

## Counting rules and limitations

- A satellite QSO is identified when `SAT_NAME` is present or `PROP_MODE` is `SAT`/`SATELLITE`. If neither field is present in LoTW's returned record, it cannot reliably be identified as satellite.
- VUCC is a contact summary of unique four-character Maidenhead squares, not band-specific official VUCC credit.
- WAPC and WAJA require the relevant `STATE` field. Missing province/prefecture information is not guessed from a grid or callsign.
- WAIPA follows the Look4Sat-style resolution sequence using the contacted station's locator, IOTA, province and callsign-allocation data. Ambiguous contacts are not forced into a province.
- LoTW may not return all grid, IOTA, satellite, or mode fields for every QSO. Missing metadata can reduce the corresponding counts.
- The regional award totals (34, 47, and 38) are fixed coverage denominators used by this badge, not a statement of award eligibility.

## Data source, attribution, and license

- LoTW ADIF query service: https://lotw.arrl.org/lotw-help/developer-query-qsos-qsls/
- WAIPA boundary data and resolver logic are adapted from [Look4Sat](https://github.com/atsunatsu/Look4Sat). See [data/README.md](data/README.md) for attribution.
- This project is distributed under the GNU General Public License v3.0; see [LICENSE](LICENSE).
