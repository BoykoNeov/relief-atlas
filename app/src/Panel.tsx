import {
  ancestry,
  displayName,
  heightDisagreement,
  mappedArea,
  peakHeight,
  peakName,
  SOURCE_NAMES,
  type Feature,
  type Peak,
  type Region,
} from "./data";

interface Props {
  region: Region;
  selected: string;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
};

const km2 = (v: number) => `${Math.round(v).toLocaleString("en-GB")} km²`;
const metres = (v: number) => `${v.toLocaleString("en-GB")} m`;
const count = (v: number) => v.toLocaleString("en-GB");

export function Panel({ region, selected, onPick }: Props) {
  const f = region.byId.get(selected);
  if (!f) return <aside className="panel" />;
  const chain = ancestry(region.byId, f.id);
  const area = mappedArea(f);
  const children = f.children.map((c) => region.byId.get(c)).filter((c): c is Feature => !!c);
  const otherNames = Object.entries(f.names).filter(([lang, n]) => lang !== "en" && n !== f.name);
  const peakInfo = region.peaks.ranges[f.id];
  const top = (peakInfo?.highest_peaks ?? []).map((id) => region.peakById.get(id)).filter((p): p is Peak => !!p);
  const highest = top[0];
  const disagree = highest ? heightDisagreement(highest) : [];

  return (
    <aside className="panel">
      <nav className="crumbs" aria-label="Breadcrumb">
        {chain.map((a, i) => (
          <span key={a.id}>
            {i > 0 && <span className="sep">›</span>}
            {a.in_region && a.id !== f.id ? (
              <button onClick={() => onPick(a.id)}>{displayName(a)}</button>
            ) : (
              <span className={a.id === f.id ? "here" : "outside"}>{displayName(a)}</span>
            )}
          </span>
        ))}
      </nav>

      <h1>{displayName(f)}</h1>
      <p className="kind">
        {f.gmba_kind}
        {f.support === "unnamed" && " · area not covered by a named sub-range"}
      </p>

      <dl className="facts">
        {area && (
          <>
            <dt>Mapped area</dt>
            <dd>{km2(area.value)}</dd>
          </>
        )}
        {peakInfo && (
          <>
            <dt>Highest point</dt>
            <dd>
              {highest ? (
                <>
                  {peakName(highest)}, {metres(peakHeight(highest)!.value)}
                  {disagree.length > 0 && <sup className="fn">1</sup>}
                </>
              ) : (
                <span className="muted">No named peak with a published height inside this outline</span>
              )}
            </dd>
            <dt>Named peaks</dt>
            <dd>
              {count(peakInfo.peaks)} <span className="muted">({count(peakInfo.peaks_with_height)} with a published height)</span>
            </dd>
          </>
        )}
        {f.countries.length > 0 && (
          <>
            <dt>Countries</dt>
            <dd>{f.countries.join(", ")}</dd>
          </>
        )}
      </dl>

      {children.length > 0 && (
        <section>
          <h2>Sub-ranges ({children.length})</h2>
          <ul className="children">
            {children.map((c) => {
              const a = mappedArea(c);
              return (
                <li key={c.id}>
                  <button onClick={() => onPick(c.id)}>
                    <span>{displayName(c)}</span>
                    {a && <span className="num">{km2(a.value)}</span>}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {top.length > 1 && (
        <section>
          <h2>Highest peaks</h2>
          <ul className="children peaks">
            {top.map((p) => (
              <li key={p.id}>
                <span>{peakName(p)}</span>
                <span className="num">{metres(peakHeight(p)!.value)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {(otherNames.length > 0 || f.local_names) && (
        <section>
          <h2>Other names</h2>
          <dl className="names">
            {otherNames.map(([lang, n]) => (
              <div key={lang}>
                <dt>{LANGS[lang] ?? lang}</dt>
                <dd lang={lang}>{n}</dd>
              </div>
            ))}
            {f.local_names && (
              <div>
                <dt>Local</dt>
                <dd>{f.local_names}</dd>
              </div>
            )}
          </dl>
        </section>
      )}

      <footer className="note">
        {highest && disagree.length > 0 && (
          <p>
            <sup>1</sup> {peakName(highest)}: {metres(peakHeight(highest)!.value)} from{" "}
            {SOURCE_NAMES[peakHeight(highest)!.source]}; sources differ:{" "}
            {disagree.map((h) => `${SOURCE_NAMES[h.source] ?? h.source} ${metres(h.value)}`).join(", ")}.
          </p>
        )}
        {peakInfo && (
          <p>
            Peaks from GeoNames (CC BY 4.0), Wikidata and Natural Earth. The highest point is the highest named
            peak inside the outline with a published height, not the highest cell of an elevation model.
          </p>
        )}
        Outline from GMBA Mountain Inventory v2 (ID {f.source_ids.gmba}). GMBA draws range borders along
        rivers and valleys, which can differ from textbook maps. Mapped area is computed from the outline.
        {f.source_ids.wikidata && (
          <>
            {" "}
            Wikidata{" "}
            <a href={`https://www.wikidata.org/wiki/${f.source_ids.wikidata}`} target="_blank" rel="noreferrer">
              {f.source_ids.wikidata}
            </a>
            .
          </>
        )}
      </footer>
    </aside>
  );
}
