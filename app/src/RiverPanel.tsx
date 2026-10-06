import { mappedLength, riverAncestry, riverLength, SOURCE_NAMES, type Region, type River, type RiverRef } from "./data";

interface Props {
  region: Region;
  river: River;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
};

const km = (v: number) => `${v.toLocaleString("en-GB")} km`;
const km2 = (v: number) => `${v.toLocaleString("en-GB")} km²`;

/** A river, mouth or tributary: a link when it is drawn on the map. */
function Ref({ r, onPick }: { r: RiverRef; onPick: (id: string) => void }) {
  const name = r.name ?? r.wikidata;
  return r.id ? (
    <button className="link" onClick={() => onPick(r.id!)}>
      {name}
    </button>
  ) : (
    <>{name}</>
  );
}

export function RiverPanel({ region, river: r, onPick }: Props) {
  const chain = riverAncestry(region.riverById, r.id);
  const length = riverLength(r);
  const mapped = mappedLength(r);
  const stated = length.source !== "computed";
  const otherLengths = r.facts.length_km.filter((l) => l !== length && l.source !== "computed");
  const basin = r.facts.basin_km2?.[0];
  const otherNames = Object.entries(r.names).filter(([lang, n]) => lang !== "en" && n !== r.name);
  const hidden = r.tributaries_total - r.tributaries.length;
  const traced = r.geometry_source === "hydrorivers";

  return (
    <aside className="panel">
      <nav className="crumbs" aria-label="Breadcrumb">
        <span className="outside">Rivers</span>
        {chain.map((a) => (
          <span key={a.id}>
            <span className="sep">›</span>
            {a.id !== r.id ? (
              <button onClick={() => onPick(a.id)}>{a.name}</button>
            ) : (
              <span className="here">{a.name}</span>
            )}
          </span>
        ))}
      </nav>

      <h1>{r.name}</h1>
      <p className="kind">
        river
        {r.mouth.length > 0 && (
          <>
            {" "}
            · flows into{" "}
            {r.mouth.map((m, i) => (
              <span key={m.wikidata}>
                {i > 0 && ", "}
                <Ref r={m} onPick={onPick} />
              </span>
            ))}
          </>
        )}
      </p>

      <dl className="facts">
        <dt>{stated ? "Length" : "Mapped length"}</dt>
        <dd>
          {km(length.value)}
          {stated && mapped && <sup className="fn">1</sup>}
        </dd>
        {basin && (
          <>
            <dt>Basin area</dt>
            <dd>{km2(basin.value)}</dd>
          </>
        )}
        {r.countries.length > 0 && (
          <>
            <dt>Countries</dt>
            <dd>{r.countries.join(", ")}</dd>
          </>
        )}
      </dl>

      {r.tributaries.length > 0 && (
        <section>
          <h2>Tributaries</h2>
          <ul className="children tributaries">
            {r.tributaries.map((t) =>
              t.id ? (
                <li key={t.wikidata}>
                  <button onClick={() => onPick(t.id!)}>
                    <span>{t.name ?? t.wikidata}</span>
                    <span className="num">on the map</span>
                  </button>
                </li>
              ) : (
                <li key={t.wikidata} className="plain">
                  <span>{t.name ?? t.wikidata}</span>
                </li>
              ),
            )}
          </ul>
          {hidden > 0 && <p className="muted more">and {hidden} more listed in Wikidata</p>}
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
        {r.claims?.map((c) => <p key={c}>{c}</p>)}
        {stated && mapped && (
          <p>
            <sup>1</sup> {km(length.value)} from {SOURCE_NAMES[length.source] ?? length.source}
            {otherLengths.length > 0 && <> (also given: {otherLengths.map((l) => km(l.value)).join(", ")})</>}. The
            line drawn here measures {km(mapped.value)}:{" "}
            {traced
              ? "it follows one course from source to mouth, which may differ from the course the stated length counts."
              : "Natural Earth lines are simplified, so they run shorter than the river."}
          </p>
        )}
        {r.note && <p>{r.note}</p>}
        {region.rivers.note && <p>{region.rivers.note}</p>}
        {traced ? (
          <>
            <p>
              Line traced from HydroRIVERS (HydroSHEDS v1), mouth segment {r.source_ids.hyriv}, and checked
              {r.checked && <> on {r.checked}</>} against Wikidata's source and mouth points. Only used because
              Natural Earth lacks this river.
            </p>
            {region.rivers.attribution.hydrosheds && <p>{region.rivers.attribution.hydrosheds}</p>}
            {region.rivers.attribution.hydrorivers && <p>{region.rivers.attribution.hydrorivers}</p>}
          </>
        ) : (
          <>
            <p>
              Line from Natural Earth 1:10m rivers (public domain).
              {r.source_ids.ne_pieces?.length
                ? " Natural Earth draws it, or part of it, as part of another river's line; it is shown under this river's name after review."
                : ""}
            </p>
            {r.geometry_source === "natural_earth+hydrorivers" && (
              <>
                <p>
                  Its upper course, which no Natural Earth line draws, is traced from HydroRIVERS (HydroSHEDS v1),
                  mouth segment {r.source_ids.hyriv}, and checked{r.checked && <> on {r.checked}</>} against
                  Wikidata's source point.
                </p>
                {region.rivers.attribution.hydrosheds && <p>{region.rivers.attribution.hydrosheds}</p>}
                {region.rivers.attribution.hydrorivers && <p>{region.rivers.attribution.hydrorivers}</p>}
              </>
            )}
          </>
        )}
        Length, basin, mouth and tributaries from Wikidata
        {r.source_ids.wikidata && (
          <>
            {" "}
            <a href={`https://www.wikidata.org/wiki/${r.source_ids.wikidata}`} target="_blank" rel="noreferrer">
              {r.source_ids.wikidata}
            </a>
          </>
        )}
        .
      </footer>
    </aside>
  );
}
