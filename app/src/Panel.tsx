import { ancestry, displayName, mappedArea, type Feature, type Region } from "./data";

interface Props {
  region: Region;
  selected: string;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
};

const km2 = (v: number) => `${Math.round(v).toLocaleString("en-GB")} km²`;

export function Panel({ region, selected, onPick }: Props) {
  const f = region.byId.get(selected);
  if (!f) return <aside className="panel" />;
  const chain = ancestry(region.byId, f.id);
  const area = mappedArea(f);
  const children = f.children.map((c) => region.byId.get(c)).filter((c): c is Feature => !!c);
  const otherNames = Object.entries(f.names).filter(([lang, n]) => lang !== "en" && n !== f.name);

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
