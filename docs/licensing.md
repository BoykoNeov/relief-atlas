# Data licensing

The app is **private and single-user** (ADR 0006): it is not published or distributed. Statuses below assume that. If the app ever becomes public, re-check every row first; HydroSHEDS v1 in particular would then be blocked.

A source is used only if it is listed here as **Cleared**. Every source's attribution appears on the app's About/credits screen, and a short form sits in the map's attribution control.

Checked 2026-09-26. "Checked" = read from the provider's own licence text or page on that date. "Not re-checked" = taken from the project brief; confirm before release.

| Source | Status | Licence | Checked against |
|---|---|---|---|
| Natural Earth (vector + NE II rasters) | Cleared | Public domain | Not re-checked |
| GMBA Mountain Inventory v2.0 | Cleared | CC BY 4.0 | LICENSE file in github.com/GMBA-biodiversity/Inventory (read directly) |
| Wikidata | Cleared | CC0 | Not re-checked |
| GeoNames | Cleared | CC BY 4.0 | download.geonames.org/export/dump/readme.txt and geonames.org/export "Terms and conditions" (read directly, 2026-09-27) |
| ESA WorldCover 10 m | Cleared | CC BY 4.0 | ESA WorldCover download/data pages (via search, 2026-09-26) — read the exact citation text from esa-worldcover.org before release |
| Copernicus DEM GLO-30 / GLO-90 | Cleared, with conditions | Copernicus DEM licence (free, incl. commercial; reproduce, distribute, modify) | Licence PDF "Licence for Copernicus DEM instance COP-DEM-GLO-30-F" |
| HydroSHEDS v1 / HydroRIVERS | Cleared for private use only | Custom WWF licence | HydroSHEDS Technical Documentation v1.4, Appendix A |
| HydroSHEDS v2 | Not yet available for Africa | CC BY 4.0 | hydrosheds.org/products/hydrosheds-v2 (Americas only as of 2026-09) |
| ESA CCI Land Cover 300 m | **Not used** | Custom ESA CCI licence | Search summary of CDS licence page; commercial promotion needs prior approval |
| OpenStreetMap | Not used | ODbL (share-alike) | Ask before adding |

## Notes per source

### GeoNames — CC BY 4.0
The dump readme says: "This work is licensed under a Creative Commons Attribution 4.0 License". The terms page asks to "give credit to GeoNames when using data or web services with a link or another reference to GeoNames". Data is provided "as is", without warranty of accuracy.

Map attribution short form: "Peaks: GeoNames (CC BY 4.0), Wikidata (CC0)", with a link to geonames.org on the credits screen.

### GMBA Mountain Inventory v2.0 — CC BY 4.0
Attribution — both must be cited (wording from earthenv.org/mountains, confirmed 2026-09-26 at download):
- Paper: Snethlage, M.A., et al. (2022) "A hierarchical inventory of the world's mountains for global comparative mountain science", *Scientific Data* 9, 149. https://doi.org/10.1038/s41597-022-01256-y
- Dataset: Snethlage, M.A., et al. (2022) GMBA Mountain Inventory v2. GMBA-EarthEnv. https://doi.org/10.48601/earthenv-t9k2-1407

Map attribution short form: "Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0)".

### Copernicus DEM — conditions
From Article 6 of the licence:
- Because we modify the data (hillshade), show: "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved". Use the WorldDEM-90 wording if we use GLO-90.
- Add to our legal notice: "The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30".
- Don't suggest endorsement by Copernicus/ESA.
- GLO-30 is free worldwide except for two countries (per the Copernicus pages; which two not yet confirmed — check they are outside our regions).

### HydroSHEDS v1 / HydroRIVERS — private use only
The product pages say "freely available for scientific, educational and commercial use", but the licence agreement they point to (Technical Documentation v1.4, Appendix A) says:
- Distribution only when incorporated into a derivative product, to end users under an end-user licence "at least as protective" as WWF's (2.1.2). The data may not be distributed as a stand-alone product.
- The licensee must protect against unauthorised copying and distribution (2.1.3). A public static vector-tile file is trivially extractable.
- The licensee indemnifies WWF (5.2), and a long copyright statement is required (Exhibit B).

These clauses restrict distribution. A private app used only by its owner distributes nothing, so we use v1. Still show the Exhibit B copyright statement on the credits screen. If the app ever becomes public, this row flips to blocked: ask the HydroSHEDS team for written permission, or switch to HydroSHEDS v2 (CC BY 4.0) once it covers Africa. This is our reading of the licence text, not legal advice.

### ESA CCI Land Cover — why it is not used
Its licence covers educational and scientific use, and commercial promotion needs prior approval from the project. WorldCover (CC BY 4.0) covers the same need.
