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

## Not yet decided

Other contested names (seas such as the Sea of Japan or the Persian Gulf, disputed regions) have no
entry yet and stay out of quizzes until they do.
