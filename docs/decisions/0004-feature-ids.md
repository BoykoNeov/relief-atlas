# 0004 — Our own stable feature IDs; Wikidata ID is optional

- Status: accepted
- Date: 2026-09-26

## Context

The brief made the Wikidata QID the join key across sources. Many deep GMBA sub-ranges, plateaus and basins have no Wikidata item, and one Wikidata item can correspond to several polygons (or the reverse).

## Decision

- Every feature gets an internal ID that we assign and never reuse. It stays stable across pipeline runs.
- Source IDs are attributes: `gmba_id`, `hyriv_id`, `ne_id`, `geonames_id`, `wikidata` (all optional).
- Wikidata QID is the preferred key for joining sources *when present*, never the primary key.

## Consequences

- The ID assignment needs a persisted mapping file (source IDs → internal ID) so re-runs don't renumber features. Quiz progress is keyed on internal IDs.
- The importance score (Wikidata sitelink count) needs a fallback for features without a QID: hierarchy depth and mapped area.
