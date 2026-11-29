# Data licensing

The app is **private and single-user** (ADR 0006): it is not published or distributed. Statuses below assume that. If the app ever becomes public, re-check every row first; HydroSHEDS v1 in particular would then be blocked.

**Public source repository (2026-11-28, ADR 0006's update).** The code is on GitHub under the MIT licence (`LICENSE`, code only; each data source keeps its own licence). The repository holds no source data and no built map data, so it distributes none of the sources below. Never publish `data/`, a built `app/dist`, a hosted copy of the app or a data release while HydroSHEDS v1 is used: they carry its traced rivers.

A source is used only if it is listed here as **Cleared**. Every source's attribution appears on the app's About/credits screen, and a short form sits in the map's attribution control.

Checked 2026-09-26. "Checked" = read from the provider's own licence text or page on that date. "Not re-checked" = taken from the project brief; confirm before release.

| Source | Status | Licence | Checked against |
|---|---|---|---|
| Natural Earth (vector + NE II rasters) | Cleared | Public domain | Not re-checked |
| GMBA Mountain Inventory v2.0 | Cleared | CC BY 4.0 | LICENSE file in github.com/GMBA-biodiversity/Inventory (read directly) |
| SOIUSA mountain groups (ARPA Piemonte) | Cleared | CC BY 4.0 | Metadata record arlpa_to:12.03.01-D_2016-09-20-15:00 on geoportale.piemonte.it (read directly, 2026-11-29) |
| Wikidata | Cleared | CC0 | Not re-checked |
| GeoNames | Cleared | CC BY 4.0 | download.geonames.org/export/dump/readme.txt and geonames.org/export "Terms and conditions" (read directly, 2026-09-27) |
| ESA WorldCover 10 m | Cleared | CC BY 4.0 | ESA WorldCover download/data pages (via search, 2026-09-26) — read the exact citation text from esa-worldcover.org before release |
| Copernicus DEM GLO-30 / GLO-90 | Cleared, with conditions | Copernicus DEM licence (free, incl. commercial; reproduce, distribute, modify) | Licence PDF "Licence for Copernicus DEM instance COP-DEM-GLO-30-F" |
| HydroSHEDS v1 / HydroRIVERS | Cleared for private use only | Custom WWF licence | HydroSHEDS Technical Documentation v1.4, Appendix A (read directly, 2026-09-27); HydroRIVERS Technical Documentation v1.0 §4 |
| HydroSHEDS v2 | Not yet available for Africa | CC BY 4.0 | hydrosheds.org/products/hydrosheds-v2 (Americas only as of 2026-09) |
| ESA CCI Land Cover 300 m | **Not used** | Custom ESA CCI licence | Search summary of CDS licence page; commercial promotion needs prior approval |
| OpenStreetMap | Not used | ODbL (share-alike) | Ask before adding |
| EB Garamond (map label font) | Cleared | SIL Open Font License 1.1 | OFL.txt in github.com/octaviopardo/EBGaramond12 at commit 106a4a6 (read directly, 2026-10-07) |

## Notes per source

### GeoNames — CC BY 4.0
The dump readme says: "This work is licensed under a Creative Commons Attribution 4.0 License". The terms page asks to "give credit to GeoNames when using data or web services with a link or another reference to GeoNames". Data is provided "as is", without warranty of accuracy.

Map attribution short form: "Peaks: GeoNames (CC BY 4.0), Wikidata (CC0)", with a link to geonames.org on the credits screen.

### Natural Earth and Wikidata for plains, plateaus and deserts
Natural Earth region polygons and playas (dry and salt lakes; public domain) give the outlines; Wikidata (CC0) the named points, names and stated figures (ADR 0008). Neither requires attribution; we credit them anyway.

Map attribution short form: "Plains, plateaus, deserts: Natural Earth, Wikidata".

### Natural Earth countries and provinces
Which land belongs to a continent comes from Natural Earth's admin-0 countries and, for Russia's Asian and European parts, European Turkey, French Guiana and Bonaire, its admin-1 provinces (`ne_10m_admin_1`, ADR 0010, ADR 0011, ADR 0012). Land that another country claims, for the panel's notes under `docs/naming.md`, comes from its breakaway and disputed areas (`ne_10m_admin_0_disputed_areas`, ADR 0012). Public domain like the rest of Natural Earth; the land is drawn but not credited separately. The Antarctica map (ADR 0016) also reads its Antarctic ice shelves (`ne_10m_antarctic_ice_shelves`, painted as ice, not sea) and its Antarctic claims (`ne_10m_antarctic_claims`, the panel's note on who claims a feature's land), both public domain, version 4.1.0.

### Natural Earth for Antarctica's mountain ranges
GMBA has no Antarctica, so that map's range outlines are Natural Earth's region polygons of the class `Range/mtn` (public domain; ADR 0016, the owner's choice). The map's attribution adds "Natural Earth" to the mountain outlines there.

### EB Garamond — SIL Open Font License 1.1
Not data: the font the map draws its names with (ADR 0013). The page's own text already used it from Google Fonts. The three static files (Medium, SemiBold, Medium Italic) are served unmodified next to the app, from `data/out/fonts`, with the licence text (`OFL.txt`) beside them, as the OFL asks: the fonts "can be bundled, embedded, redistributed and/or sold with any software provided that any reserved names are not used by derivative works" and the copyright notice and licence go with them. No Reserved Font Name is declared. Copyright 2017 The EB Garamond Project Authors; 2025 Deborah Khodanovich (RCS citation glyphs). No attribution on the map is required.

### GMBA Mountain Inventory v2.0 — CC BY 4.0
Attribution — both must be cited (wording from earthenv.org/mountains, confirmed 2026-09-26 at download):
- Paper: Snethlage, M.A., et al. (2022) "A hierarchical inventory of the world's mountains for global comparative mountain science", *Scientific Data* 9, 149. https://doi.org/10.1038/s41597-022-01256-y
- Dataset: Snethlage, M.A., et al. (2022) GMBA Mountain Inventory v2. GMBA-EarthEnv. https://doi.org/10.48601/earthenv-t9k2-1407

Map attribution short form: "Mountain outlines: GMBA Mountain Inventory v2 (CC BY 4.0)".

### SOIUSA mountain groups (ARPA Piemonte) — CC BY 4.0
The outlines of the Alps' 870 SOIUSA groups, plus three ARPA added on the Klagenfurt plain (ADR 0018), from ARPA Piemonte's map service `webgis.arpa.piemonte.it/ags/rest/services/topografia_dati_di_base/SOIUSA/MapServer` (layer 11). Its metadata record on the Piemonte geoportal (`arlpa_to:12.03.01-D_2016-09-20-15:00`, read 2026-11-29) gives the licence: "Licenza Creative Commons Attribuzione 4.0 Internazionale (attribuzione: Arpa Piemonte - Geoportale)". The service's own copyright text says use is free and the author must be cited: Massimo Accorsi, who digitised the outlines by hand. Credit both:
- Outlines: Arpa Piemonte - Geoportale, digitised by Massimo Accorsi (CC BY 4.0).
- The division and its names: Sergio Marazzi et al., *Atlante orografico delle Alpi. SOIUSA*, Priuli & Verlucca, 2005.

Map attribution short form: "Alpine groups: SOIUSA (S. Marazzi et al.), outlines Arpa Piemonte (CC BY 4.0)".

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

These clauses restrict distribution. A private app used only by its owner distributes nothing, so we use v1. Still show the Exhibit B copyright statement on the credits screen.

Exhibit B (p. 29), with our product name filled in. The app shows it in the panel of every gap-filled river (text in `pipeline/features/rivers.py`, carried in `rivers.json`) until a credits screen exists:

> This product Relief Atlas incorporates data from the HydroSHEDS version 1 database which is © World Wildlife Fund, Inc. (2006-2022) and has been used herein under license. WWF has not evaluated the data as altered and incorporated within Relief Atlas, and therefore gives no warranty regarding its accuracy, completeness, currency or suitability for any particular purpose. Portions of the HydroSHEDS v1 database incorporate data which are the intellectual property rights of © USGS (2006-2008), NASA (2000-2005), ESRI (1992-1998), CIAT (2004-2006), UNEP-WCMC (1993), WWF (2004), Commonwealth of Australia (2007), and Her Royal Majesty and the British Crown and are used under license. The HydroSHEDS v1 database and more information are available at https://www.hydrosheds.org.

HydroRIVERS citation (its Technical Documentation v1.0, §4.2): Lehner, B., Grill G. (2013): Global river hydrography and network routing: baseline data and new approaches to study the world's large river systems. Hydrological Processes, 27(15): 2171–2186.

Map attribution short form: "Rivers: Natural Earth, Wikidata, HydroSHEDS v1 (© World Wildlife Fund, Inc. 2006-2022)", on a map with rivers traced from HydroRIVERS (Africa, Asia and Europe; Europe's also from Natural Earth's Europe river supplement, North America's from its North America supplement, and Natural Earth's Australia supplement downloaded for Oceania's review, all public domain like the rest of Natural Earth). If the app ever becomes public, this row flips to blocked: ask the HydroSHEDS team for written permission, or switch to HydroSHEDS v2 (CC BY 4.0) once it covers Africa and Asia. This is our reading of the licence text, not legal advice.

### ESA CCI Land Cover — why it is not used
Its licence covers educational and scientific use, and commercial promotion needs prior approval from the project. WorldCover (CC BY 4.0) covers the same need.
