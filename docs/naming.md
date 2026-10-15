# Naming policy

What the app calls places whose name or status is contested. A contested name or place appears in
quizzes only once it has an entry here (CLAUDE.md, "Known data issues").

## Crimea

Decided by the owner, 2026-09-29: "Crimea is Crimea".

- The peninsula is **Crimea**, in every panel and quiz. Features in it keep their own names (the
  Crimean Mountains, Roman-Kosh).
- The panel's "Countries" line says **Crimea**, not Russia or Ukraine, where a source names either
  country only because of the part of the feature that lies in Crimea. A feature that also lies in
  that country outside Crimea keeps it: the Pontic–Caspian steppe keeps Russia and Ukraine, GMBA's
  East European Highlands keep Ukraine. A list that names neither country gets nothing added.
- Crimea's land is Natural Earth's provinces Crimea (UA-43) and Sevastopol (UA-40). Natural Earth
  files both under Russia; GMBA lists the Crimean Mountains under Ukraine; Wikidata gives both.
- Applied in the pipeline (`pipeline/features/naming.py`), where the mountain, river and terrain
  steps write a feature's countries. Peaks carry no countries. The map draws no country borders.
- Crimean features may appear in quizzes.

On the Europe map (2026-09-29) this changes two features: the Crimean Mountains (GMBA: UKR) and the
Southwestern Plain (Wikidata: Ukraine, Russia) both read "Crimea".

## The Falklands, South Georgia and Essequibo

Decided by the owner, 2026-10-01 (ADR 0012): the English name, the other side's name in a note.

- The islands are the **Falkland Islands**, and **South Georgia and the South Sandwich Islands**, as
  the sources name them, in every panel and quiz. Features on them keep their own names (West
  Falkland, Mount Usborne). The panel notes that Argentina claims them, and that it calls the Falklands
  the **Islas Malvinas** (South Georgia: Islas Georgias del Sur y Sandwich del Sur).
- Guyana's land west of the Essequibo River is shown as **Guyana's**, as the sources give it. The panel
  notes that Venezuela claims it and calls it **Guayana Esequiba**.
- The claimed land is Natural Earth's disputed-areas layer (`ne_10m_admin_0_disputed_areas`: "Falkland
  Is.", "S. Georgia", "S. Sandwich Is.", "West of Essequibo River"). A range, river or plain or plateau
  gets the note when more than a sliver of it lies there (as for Crimea: 10 km² of an outline, 1 km of a
  line, or the point itself), so the Guiana Highlands and South America itself carry the Essequibo note.
  Peaks carry no note of their own; their range's panel has it.
- Applied in the pipeline (`pipeline/features/naming.py`, `claims`); the countries line is unchanged.
- These features may appear in quizzes.

## Belize, Navassa, Denali and the Gulf of Mexico

Decided by the owner, 2026-10-07 (ADR 0014): as for the Falklands, the name most sources use, and the
other side's claim or name in a note.

- Belize is **Belize**, as the sources give it. Natural Earth's disputed-areas layer has the part south
  of the Sibun River ("Belize"), which Guatemala claims; a range, river or plain or plateau more than a
  sliver of which lies there gets the note "Guatemala claims the part of Belize south of the Sibun River"
  (the Maya Mountains, for example), by the rule above.
- Navassa Island is shown as the sources give it (Natural Earth: the United States' Minor Outlying
  Islands). Its note: Haiti claims it; in French it is the île de la Navasse (Natural Earth's NAME_FR).
  No range, river or plain lies on it.
- The highest peak of North America is **Denali**, the name Wikidata gives (its English name is now the
  label it shares across languages, "mul"). The panel notes that the United States government has called
  it Mount McKinley since 2025. The note goes with the peak (`NAME_NOTES` in
  `pipeline/features/naming.py`), so it shows in the panel of every range Denali tops.
- The **Gulf of Mexico** keeps that name, Wikidata's English label. Where a river flows into it, the
  river's panel notes that the United States government has called it the Gulf of America since 2025.
  The map draws no sea names.
- These features may appear in quizzes.

## Guantánamo Bay, Hans Island, the Sapodilla Cayes, Serranilla and Bajo Nuevo

Decided by the owner, 2026-10-14 (ADR 0014, stage 7): as for the Falklands, the name the sources use,
and who claims the place in a note. The areas are Natural Earth's disputed-areas layer; a range, river or
plain or plateau more than a sliver of which lies there gets the note, by the rule above.

- **Guantánamo Bay** (the United States' naval base): "Guantánamo Bay is leased to the United States by
  Cuba; Cuba claims it back."
- **Hans Island**: "Canada and Denmark both claimed Hans Island; they agreed in 2022 to split it."
  Natural Earth's layer still has the island whole, administered by Denmark and claimed by Canada.
- **Sapodilla Cayes**: "The Sapodilla Cayes are Belize's; Guatemala and Honduras claim them."
- **Serranilla Bank** and **Bajo Nuevo Bank**, each with the claimants Natural Earth names: Colombia,
  Honduras, Nicaragua and the United States for Serranilla; Colombia, Jamaica, Nicaragua and the United
  States for Bajo Nuevo.
- No range, river or plain or plateau lies on any of them (2026-10-14), so no panel shows these notes yet.
- These places may appear in quizzes.

## Antarctica

Decided by the owner, 2026-10-15 (ADR 0016): south of 60° S, the Antarctic Treaty's limit, a feature's
"Countries" line says "Antarctica", whatever its sources say, and the panel notes who claims the land it
lies in and that the Treaty sets claims aside. The claims are Natural Earth's official Antarctic claims
(Argentina, Australia, Chile, France, New Zealand, Norway, the United Kingdom); its historic German and
unofficial Brazilian ones are left out. The note has three forms (`antarctic_claims` in
`pipeline/features/naming.py`):

- "Claimed by Chile and the United Kingdom." (every claimant whose sector more than a sliver of the
  feature lies in; Argentina's, Chile's and the United Kingdom's overlap on the Peninsula),
- "Claimed in part by New Zealand; the rest lies in Marie Byrd Land, which no country claims.",
- "No country claims this part of Antarctica (Marie Byrd Land)." (90° W to 150° W, between the Chilean
  and New Zealand sectors),

each followed by "The Antarctic Treaty (1959) sets territorial claims aside: it neither recognises nor
rejects them, and no new claim may be made." Antarctic place names differ by country (Argentina, Chile and
the United Kingdom name the Peninsula's features each in their own way); the map shows the name its
sources give in English, and other languages' names under "Other names". The sub-Antarctic islands north
of 60° S are not claims: Bouvet Island is Norway's, the Prince Edward Islands South Africa's, Crozet and
Kerguelen France's, Heard and McDonald Australia's, and their Countries line says so. Antarctic features
may appear in quizzes.

## Not yet decided

Other contested names (seas such as the Sea of Japan or the Persian Gulf, disputed regions) have no entry
yet and stay out of quizzes until they do. On the South America map these include the smaller border
disputes in Natural Earth's disputed-areas layer: the Tigri Area (Courantyne headwaters, Guyana and
Suriname), the Lawa headwaters (French Guiana and Suriname), the Corner of Artigas and the Brazilian
Island (Brazil and Uruguay), the Southern Patagonian Ice Field (Chile and Argentina; Natural Earth lists
it as a country of its own) and Bird Island (Isla Aves, Venezuela's).
