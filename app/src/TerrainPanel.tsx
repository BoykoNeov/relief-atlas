import {
  displayName,
  mappedArea,
  OUTLINE_SOURCES,
  SOURCE_NAMES,
  TERRAIN_KINDS,
  terrainAncestry,
  type Fact,
  type Region,
  type Terrain,
} from "./data";

interface Props {
  region: Region;
  terrain: Terrain;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
};

const km2 = (v: number) => `${v.toLocaleString("en-GB")} km²`;
const metres = (v: number) => `${v.toLocaleString("en-GB")} m`;

/** A plain, plateau, desert, erg, hamada or chott (ADR 0008). */
export function TerrainPanel({ region, terrain: t, onPick }: Props) {
  const chain = terrainAncestry(region.terrainById, t.id);
  const mapped = t.facts.mapped_area_km2?.find((a) => a.source === "computed");
  const stated = t.facts.area_km2?.[0];
  const elevation = t.facts.elevation_m?.[0];
  const children = t.children.map((c) => region.terrainById.get(c)).filter((c): c is Terrain => !!c)
    .sort((a, b) => a.name.localeCompare(b.name, "en"));
  const otherNames = Object.entries(t.names).filter(([lang, n]) => lang !== "en" && n !== t.name);
  const range = t.range ? region.byId.get(t.range) : undefined;
  const rangeArea = range && mappedArea(range);

  // Numbered notes: a stated area next to a mapped one, and elevations the sources give differently.
  const notes: { key: string; text: string }[] = [];
  if (stated && mapped) {
    notes.push({
      key: "area",
      text: `${km2(stated.value)} as stated in ${SOURCE_NAMES[stated.source] ?? stated.source}. The outline drawn
        here measures about ${km2(mapped.value)}; its edges are approximate, so the two can differ widely.`,
    });
  }
  const others = (facts: Fact<number>[] | undefined, shown: Fact<number> | undefined) =>
    (facts ?? []).filter((f) => shown && f.value !== shown.value);
  if (others(t.facts.elevation_m, elevation).length > 0) {
    notes.push({
      key: "elevation",
      text: `Wikidata gives more than one elevation: ${t.facts.elevation_m!.map((e) => metres(e.value)).join(", ")}.`,
    });
  }
  const mark = (key: string) => {
    const n = notes.findIndex((x) => x.key === key) + 1;
    return n > 0 && <sup className="fn">{n}</sup>;
  };

  return (
    <aside className="panel">
      <nav className="crumbs" aria-label="Breadcrumb">
        <span className="outside">Plains, plateaus, deserts</span>
        {chain.map((a) => (
          <span key={a.id}>
            <span className="sep">›</span>
            {a.id !== t.id ? (
              <button onClick={() => onPick(a.id)}>{a.name}</button>
            ) : (
              <span className="here">{a.name}</span>
            )}
          </span>
        ))}
      </nav>

      <h1>{t.name}</h1>
      <p className="kind">
        {TERRAIN_KINDS[t.type]}
        {t.outline ? " · approximate extent" : " · location only"}
      </p>

      <dl className="facts">
        {stated && (
          <>
            <dt>Area</dt>
            <dd>
              {km2(stated.value)}
              {mark("area")}
            </dd>
          </>
        )}
        {mapped && (
          <>
            <dt>Mapped area</dt>
            <dd>
              ≈ {km2(mapped.value)} <span className="muted">(approximate outline)</span>
            </dd>
          </>
        )}
        {elevation && (
          <>
            <dt>Elevation</dt>
            <dd>
              {metres(elevation.value)}
              {mark("elevation")}
            </dd>
          </>
        )}
        {range && (
          <>
            <dt>Mountain range</dt>
            <dd>
              <button className="link" onClick={() => onPick(range.id)}>
                {displayName(range)}
              </button>
              {rangeArea && <span className="muted"> · {km2(Math.round(rangeArea.value))} in the mountain inventory</span>}
            </dd>
          </>
        )}
        {t.countries.length > 0 && (
          <>
            <dt>Countries</dt>
            <dd>{t.countries.join(", ")}</dd>
          </>
        )}
      </dl>

      {children.length > 0 && (
        <section>
          <h2>Inside it ({children.length})</h2>
          <ul className="children">
            {children.map((c) => (
              <li key={c.id}>
                <button onClick={() => onPick(c.id)}>
                  <span>{c.name}</span>
                  <span className="num">{TERRAIN_KINDS[c.type]}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {otherNames.length > 0 && (
        <section>
          <h2>Other names</h2>
          <dl className="names">
            {otherNames.map(([lang, n]) => (
              <div key={lang}>
                <dt>{LANGS[lang] ?? lang}</dt>
                <dd lang={lang}>{n}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      <footer className="note">
        {t.claims?.map((c) => <p key={c}>{c}</p>)}
        {notes.map((n, i) => (
          <p key={n.key}>
            <sup>{i + 1}</sup> {n.text}
          </p>
        ))}
        <p>{t.note}</p>
        {range && (
          <p>
            The mountain inventory used for ranges (GMBA) has a range for the same feature, {displayName(range)}. Its
            outline is drawn by different rules and can differ widely from this one, in size and in place.
          </p>
        )}
        {region.terrain.note && <p>{region.terrain.note}</p>}
        {t.outline_source
          ? `Outline from ${OUTLINE_SOURCES[t.outline_source] ?? t.outline_source} (public domain). `
          : "Location from Wikidata. "}
        {t.source_ids.wikidata && (
          <>
            Names and stated figures from Wikidata{" "}
            <a href={`https://www.wikidata.org/wiki/${t.source_ids.wikidata}`} target="_blank" rel="noreferrer">
              {t.source_ids.wikidata}
            </a>
            .
          </>
        )}
      </footer>
    </aside>
  );
}
