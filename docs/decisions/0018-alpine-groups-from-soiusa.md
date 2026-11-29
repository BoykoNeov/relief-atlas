# 0018 — Finer Alpine subdivisions from SOIUSA

- Status: accepted (plan; nothing built yet; the open questions decided 2026-11-29)
- Date: 2026-11-29

## Context

GMBA v2 (ADR 0003) is the only source of mountain outlines on the Europe map. In the Alps its finest level is 134 ranges such as the Dolomites' five parts (Fiemme, Northeastern, Northwest, Southcentral and Southeast Dolomites). The groups people know, such as Sella, Marmolada, Rosengarten, Civetta, Tofane or the Tre Cime, are not in it: the raw inventory (`GMBA_Inventory_v2.0_standard`) has nothing finer anywhere. Wikidata has many of these groups as items, but without outlines, and its "part of" links are patchy (Marmolada, Civetta, Pale di San Martino, Sexten Dolomites and Latemar were not found under the Dolomites, 2026-11-29).

**SOIUSA** (Suddivisione Orografica Internazionale Unificata del Sistema Alpino) is the standard division of the whole Alps. Sergio Marazzi led it with the Alpine countries' institutes, and published it in *Atlante orografico delle Alpi. SOIUSA* (Priuli & Verlucca, 2005). Below the two halves of the Alps it has six levels: 5 great sectors, 36 sections, 132 subsections, 333 supergroups, 870 groups and 1,625 subgroups, each bounded by named passes and valleys. **ARPA Piemonte**, an Italian regional environment agency, digitised the groups by hand from topographic maps at 1:10,000 to 1:50,000. It added three groups on the Klagenfurt plain, which Marazzi had left outside the Alps. It publishes them as an ArcGIS map service, `https://webgis.arpa.piemonte.it/ags/rest/services/topografia_dati_di_base/SOIUSA/MapServer`, under **CC BY 4.0** (attribution "Arpa Piemonte - Geoportale"; metadata record `arlpa_to:12.03.01-D_2016-09-20-15:00` on the Piemonte geoportal). The credit line names "Sergio Marazzi et al." as the division's authors and Massimo Accorsi as the digitiser.

What the service holds (measured 2026-11-29):
- Layer 11 is **873 group outlines** covering 4.86° to 16.6° E, 43.53° to 48.35° N. That is 870 plus ARPA's 3, which suggests the layer is complete. Its other polygon layers (sections, subsections, supergroups) return the same 873 outlines, so the higher levels have to be built by merging groups.
- Fields: `PT` (half), `SR` (great sector), `SZ` (section), `STS` (subsection), `SPG` (supergroup), `GR` (group), `STG` (subgroup, **empty everywhere**, so groups are the finest level) and `CODICE` (SOIUSA code, e.g. `II/C-31.III-A.1`, Gruppo di Sella).
- The names are **Italian only**, for every country ("Gruppo del Tricorno" for Triglav).
- `CODICE` is not unique twice: `II/C-34.I-E.9` is both Gruppo Pokljuka-Mežakla and Gruppo del Tricorno, and `II/A-19.I-` is both Sattnitz and Bruckberg-Lippekogel.
- One request for all 873 returns an HTML error page. Pages of 100 work (`resultOffset`, `resultRecordCount`, `f=geojson`, `outSR=4326`).

How it fits GMBA (measured on Europe's built `mountains.geojson`, 2026-11-29):
- **GMBA's Alpine ranges are SOIUSA's subsections.** The Dolomites' five GMBA parts match SOIUSA's five Dolomites subsections at an intersection-over-union of 0.91 to 0.98.
- 784 of the 873 groups lie at least 90% inside one GMBA range, 68 lie 70–90% inside one, and 21 lie less than 70% inside any one. Those 21 are nearly all at the Alps' outer rim: the Styrian and Lower Austrian Prealps, the Karawanks, Provence. Monti Sopron lies 98% outside the range that holds most of it.
- Every one of GMBA's 134 Alpine ranges would get groups (median 5, at most 22). GMBA's ranges cover 173,520 km² and SOIUSA's groups 178,306 km², with 170,597 km² shared.
- SOIUSA puts the Brenta Dolomites in the Southern Rhaetian Alps (section "Alpi Retiche meridionali", subsection "Dolomiti di Brenta"), not in the Dolomites (section 31). GMBA agrees: its Brenta group is under the Southern Rhaetian Alps (checked in Europe's `mountains.json`).

The Dolomites in SOIUSA: GMBA's five parts, then 13 supergroups (e.g. Dolomiti di Gardena, Dolomiti di Fassa, Dolomiti di Sesto, Dolomiti Ampezzane, Gruppo Pale di San Martino-Feruc), then 49 groups (Sella, Sassolungo, Puez, Odle, Catinaccio, Sciliar, Marmolada, Tofane, Cristallo, Sorapiss, Antelao, Marmarole, Pelmo, Civetta, Tre Cime di Lavaredo, Latemar, Pale di San Martino and others), from about 11 km² to 505 km². No Dolomites supergroup has a single group.

## Owner's decisions (2026-11-29)

1. **Use the source.** The licence is cleared (CC BY 4.0). Credit both ARPA Piemonte (the outlines) and Sergio Marazzi et al. (the division).
2. **No trimming, no filler.** SOIUSA's units are shown with their own outlines, even where they reach beyond their GMBA parent. This is a written exception to CLAUDE.md's rule that a parent and its children come from one source (as ADR 0016's Natural Earth ranges are, but unlike them, not cut to the parent either). Under these ranges a parent is not the union of its children. Children can stick out past the parent, and parts of the parent with no SOIUSA group stay as gaps, about 2,900 km² across the Alps. The panel says so.
3. **Names are researched one by one, as each part of the Alps is reached.** No Italian name is shown as the English one without a check. Each name has a source.

## Plan

### Rules the stages follow

- **Where a unit hangs follows SOIUSA's own nesting, not each group's overlap.** One geometric match is made per SOIUSA subsection: the GMBA range it corresponds to. Supergroups and groups follow their codes below it, wherever their outlines lie, so Monti Sopron stays under its own subsection's range.
- **Levels that add nothing are dropped.** If a subsection is the GMBA range (the usual case), it is not a level of its own: its supergroups hang straight under the GMBA range. If a GMBA range holds several subsections, the subsections are a level. A supergroup with one group is not a level: the group hangs where the supergroup would. A subsection split across several GMBA ranges is listed in stage 1 and decided case by case.
- **Keys and IDs.** Groups are keyed by `CODICE`, with the name added for the two duplicate codes (e.g. `II/C-34.I-E.9 Gruppo del Tricorno`). Supergroups and subsections are keyed by the code's prefix (`II/C-31.III-A`, `II/C-31.III`). ARPA's `OBJECTID` is not used: it can change between releases. A code without its supergroup or group part (`II/A-19.I-`, probably ARPA's Klagenfurt additions) gives no proper prefix; such units' keys are decided in stage 1. Internal IDs come from `pipeline/features/feature_ids.csv` under source `soiusa`, and the file only ever gets new lines appended (ADR 0004).
- **Outlines** are simplified like GMBA's (`mountains.simplify_deg`), merged per supergroup from the groups, and checked: siblings in SOIUSA must not overlap by more than 1 km² (they are drawn as one partition), else the build stops.
- **Facts.** A unit's mapped area is its own SOIUSA outline's, in equal area, with a note "SOIUSA outline (ARPA Piemonte); it can reach beyond the GMBA range above it". The SOIUSA code is kept as a source ID (`source_ids.soiusa`). Countries come from the outline, as for GMBA (`naming.countries`).
- **Peaks** (`pipeline/features/peaks.py`). Each range's peak count, highest point and five highest stay as now: every peak inside that range's own outline, whatever lies above it. So a group's highest point may lie outside its GMBA parent, and the parent's count is unchanged. Only a peak's single `range`, the end of its breadcrumb, needs a rule, because in an overhang a peak can lie in group G under GMBA range A while also lying in GMBA range B. **Rule (owner's decision 2026-11-29):** first the deepest GMBA range that contains the peak, then the deepest SOIUSA unit under that range that contains it. Where no GMBA range contains it, the deepest SOIUSA unit is used. So a peak's breadcrumb always matches the GMBA range it stands in. The cost is that a group's own highest point, when it stands in a neighbouring GMBA range, shows a breadcrumb through that neighbour, not through the group. **Which peaks are read at all:** `peaks.py` keeps only peaks inside its `root`, the union of the top ranges' outlines, so a peak in an overhang outside every GMBA outline would be dropped before any rule runs (Monti Sopron would show no peaks). The kept area therefore also takes the SOIUSA outlines of switched-on sections.
- **Unchecked names are shown, but not asked (owner's decision 2026-11-29).** Every SOIUSA unit of the Alps is written to `mountains.json` from stage 2. A unit without a reviewed entry in `pipeline/features/soiusa_names.yaml` carries SOIUSA's Italian name, marked `name_checked: false`, and the panel says that the name is SOIUSA's Italian one, not yet checked. The quiz leaves such units out: `askable` in `app/src/quiz.ts` skips them, so a set is asked only over its checked units (and only when at least two are). A section's names are checked in its own stage (below), which turns its units into quiz material.
- **ARPA's Klagenfurt groups are shown (owner's decision 2026-11-29)**, each with a note that SOIUSA leaves the Klagenfurt plain outside the Alps and that ARPA added the group.

### Stage 1: the source, and the match to GMBA (whole Alps)

- `pipeline/sources/fetch.py`: a new access kind `arcgis` (paged query, 100 per page, saved as one GeoJSON snapshot with its sha256, since ARPA can update the data). Manifest entry `soiusa_arpa` in `pipeline/sources/manifest.yaml`. In the same change: the entry in `docs/licensing.md` (both credits, the CC BY 4.0 notice), and a row in CLAUDE.md's sources table.
- `pipeline/features/soiusa.py`: read the snapshot, build keys, merge supergroups and subsections, check sibling overlaps, and match each subsection to its GMBA range by overlap.
- A report for the owner: the subsection to GMBA match (expect about 131 pairs; list every GMBA range that is not one subsection, and every subsection over several ranges), the 21 groups mostly outside their GMBA range, and the units whose code is a duplicate. The decided match goes into a reviewed file, `pipeline/features/soiusa_links.yaml`, keyed by subsection code, so later GMBA or ARPA changes show up as a stopped build, not a silent move.
- Nothing shown in the app yet. Stage 1 also confirms which three groups are ARPA's Klagenfurt additions.

### Stage 2: every Alpine unit in Explore, and the Dolomites end to end (pilot)

- Pipeline: `gmba.py` adds all SOIUSA units of the Alps under their GMBA ranges (Italian names where none is checked yet), with IDs, facts, colours (`display.sibling_colours`, one sibling set per parent), label points and label lines, then `peaks.py`'s rule above.
- Names, for the 13 supergroups and 49 groups: one reviewed entry each in `pipeline/features/soiusa_names.yaml`. Each entry has the English name shown, its source (English Wikipedia's article title, Wikidata's English label, a cited atlas or guide), the Wikidata item where one exists (found through Italian Wikipedia's article on the group, whose infobox gives the SOIUSA code, or by name and position), and the Italian, German and Ladin names under `names`. Where no English name exists, the rule is written in `docs/naming.md` first. **South Tyrol and Trentino** have Italian, German and Ladin names (Catinaccio, Rosengarten, Ciadenac), and a short rule for which one leads goes in `docs/naming.md` before these groups reach the quiz.
- Difficulty tiers: the new Wikidata items are added to the `wikidata_ranges_europe` query, which is fetched again, and `range_tiers.py` scores them as any range (ADR 0017, stage 2).
- App (`app/src/MapView.tsx`, `app/src/Panel.tsx`): under a range with SOIUSA children, the children are drawn as they are, overhang included. The parent's edge is drawn as a thin line over them, so it is clear where GMBA's range ends. The comment that parents equal the union of their children is corrected. The panel notes the source of the children's outlines and that they do not follow the range's edge exactly. The panel marks an unchecked Italian name as such. The quiz needs one new rule, leaving out units with `name_checked: false`; otherwise siblings come from one source and do not overlap. Check by screenshots that "Click the range" and "Name the highlighted range" work on the Dolomites' supergroups and groups, and that framing takes in the overhang.
- Review, as on the earlier maps: duplicate peaks among each new Dolomites range's five highest (`pipeline/features/peak_overrides.yaml`). The other sections' new ranges get theirs in their own stage.
- Tests: a smoke test on the Dolomites' units alone, under a minute, in place of the Atlas region, which has no Alps. It covers keys, nesting, dropped levels, the overlap check, the peak rule and the unchecked-name flag. A Europe rebuild test goes into `SLOW` in `tests/conftest.py`. Measure how much Europe's `mountains.json` and `mountains.geojson` grow.
- ADR 0018 stage 2 is written up; CLAUDE.md's GMBA row, its "Mixing outline sources" bullet and the Europe region text are updated.

### Stage 3 and on: the rest of the Alps' names, section by section

The units are already in Explore under SOIUSA's Italian names. Each stage takes one or a few sections and researches their names as in stage 2: an English name where one is in use (Triglav, not Tricorno; Bernese Alps, Mont Blanc massif), otherwise the local name in the language of its country, each with a source. Then the Wikidata links and tiers, a rebuild (the section's units become quiz material), the duplicate-peak review of its new ranges, and a write-up. The owner picks the order. A possible one: the best-known sections first (Mont Blanc, Pennine, Bernese, Ortler, Ötztal, Hohe Tauern, Julian Alps), then the rest. About 820 groups and 320 supergroups remain after the Dolomites.

## Owner's answers to the plan's questions (2026-11-29)

1. **A peak's breadcrumb in an overhang:** the GMBA range it stands in decides, then the SOIUSA unit under that range (as proposed). A group's highest point standing in a neighbouring GMBA range shows a breadcrumb through the neighbour; the group's panel still names it as its highest point.
2. **ARPA's three Klagenfurt groups:** shown, with a note that SOIUSA leaves them out of the Alps (as proposed).
3. **Units without a researched name:** shown in Explore under SOIUSA's Italian names, marked as unchecked, and kept out of the quiz until their section's names are checked (the alternative, not the proposal of showing nothing).

## Consequences

- The Alps get two to three levels more drill-down (about 1,200 more units), with the groups climbers and atlases use.
- For the first time, children can reach beyond their parent on the map. The panel says so, and areas no longer add up to the parent's.
- One more source to credit. Its names need research for every unit, which is most of the work. Until a section is done, its units show Italian names in Explore and are not asked in the quiz.
- Other mountains get nothing from this. "Where available" elsewhere needs other sources, which have not been looked for.
