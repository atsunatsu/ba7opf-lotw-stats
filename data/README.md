# WAIPA boundary data attribution

The offline province polygons in waipa_provinces.json are adapted from the 38-province award boundary asset in the Look4Sat project:

- Repository: https://github.com/atsunatsu/Look4Sat
- Asset: feature/map/src/main/assets/awards/waipa.json
- Look4Sat WAIPA data notes: https://github.com/atsunatsu/Look4Sat/blob/main/feature/map/WAIPA_DATA.md

The Look4Sat asset was derived from Indonesia GeoJSON & TopoJSON Maps (38 Provinces) by denyherianto:

- Source project: https://github.com/denyherianto/indonesia-geojson-topojson-maps-with-38-provinces
- License stated by the source project: CC BY 4.0
- License: https://creativecommons.org/licenses/by/4.0/

The data is used here to conservatively resolve LoTW-confirmed Indonesian station locations. The 38-province map reflects the current administrative map used by Look4Sat. It is not an official award-credit determination by IIHG.


## WAPC and WAJA boundary data

The WAPC and WAJA polygons in this repository are adapted from the Look4Sat award map assets:

- WAPC: https://github.com/atsunatsu/Look4Sat/blob/main/feature/map/src/main/assets/awards/wapc.json
- WAJA: https://github.com/atsunatsu/Look4Sat/blob/main/feature/map/src/main/assets/awards/waja.json
- Project source and license: https://github.com/atsunatsu/Look4Sat

The Python grid-to-region resolver and Indonesian WAIPA allocation logic are ports/adaptations of the corresponding Look4Sat implementation. These components are distributed under the GNU GPL v3; see the repository LICENSE file.
