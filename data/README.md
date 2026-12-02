# WAIPA data attribution

The offline 38-province polygons in waipa_provinces.json are adapted from the WAIPA boundary asset in the **Look4Sat** project:

- Repository: https://github.com/atsunatsu/Look4Sat
- Asset: https://github.com/atsunatsu/Look4Sat/blob/main/feature/map/src/main/assets/awards/waipa.json
- Resolver: https://github.com/atsunatsu/Look4Sat/blob/main/feature/map/src/main/java/com/rtbishop/look4sat/feature/map/WaipaGridResolver.kt
- Award calculation: https://github.com/atsunatsu/Look4Sat/blob/main/core/domain/src/main/java/com/rtbishop/look4sat/core/domain/model/AwardCalculator.kt
- IOTA mapping: https://github.com/atsunatsu/Look4Sat/blob/main/core/domain/src/main/java/com/rtbishop/look4sat/core/domain/model/WaipaIotaLookup.kt
- Callsign allocation: https://github.com/atsunatsu/Look4Sat/blob/main/core/domain/src/main/java/com/rtbishop/look4sat/core/domain/model/WaipaCallsignLookup.kt

The Python implementation ports the province-resolution precedence and the polygon/grid behavior used by Look4Sat. It also uses the same stable QSO fingerprint for optional manual overrides.

The Look4Sat project is licensed under GNU GPL v3. The corresponding license is included in this repository's LICENSE file. Changes and adaptations are documented in this repository.
