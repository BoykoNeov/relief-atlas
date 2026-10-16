import { useEffect, useState } from "react";
import {
  ancestry,
  displayName,
  heightDisagreement,
  loadPeak,
  peakHeight,
  peakName,
  SOURCE_NAMES,
  type Peak,
  type PeakPoint,
  type Region,
} from "./data";

interface Props {
  region: Region;
  point: PeakPoint;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
};

const metres = (v: number) => `${v.toLocaleString("en-GB")} m`;

/** A named peak (ADR 0007), picked on the map or from a range's list. The map's point gives its name,
 * height and range at once; the full record, with every source's height, comes from its file. */
export function PeakPanel({ region, point, onPick }: Props) {
  const [id, , , , name, height, ref, rangeId] = point;
  const [peak, setPeak] = useState<Peak | null>(() => region.peakById.get(id) ?? null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let stale = false; // another peak picked before this one's file came
    setPeak(region.peakById.get(id) ?? null);
    setFailed(false);
    loadPeak(region, id).then((p) => !stale && setPeak(p), () => !stale && setFailed(true));
    return () => {
      stale = true;
    };
  }, [region, id]);

  const chain = rangeId ? ancestry(region.byId, rangeId) : [];
  const title = peak ? peakName(peak) : (name ?? `Unnamed peak (${ref})`);
  const shown = peak ? peakHeight(peak) : undefined;
  const differ = peak ? heightDisagreement(peak) : [];
  // Ranges, from the deepest up, whose highest point this peak is.
  const highestOf = [...chain].reverse().filter((r) => region.peaks.ranges[r.id]?.highest_point === id);
  const otherNames = peak ? Object.entries(peak.names).filter(([lang, n]) => lang !== "en" && n !== peak.name) : [];
  const { geonames, wikidata } = peak?.source_ids ?? { geonames: null, wikidata: null };

  return (
    <aside className="panel">
      <nav className="crumbs" aria-label="Breadcrumb">
        {chain.map((a, i) => (
          <span key={a.id}>
            {i > 0 && <span className="sep">›</span>}
            {a.in_region ? (
              <button onClick={() => onPick(a.id)}>{displayName(a)}</button>
            ) : (
              <span className="outside">{displayName(a)}</span>
            )}
          </span>
        ))}
        <span>
          {chain.length > 0 && <span className="sep">›</span>}
          <span className="here">{title}</span>
        </span>
      </nav>

      <h1>{title}</h1>
      <p className="kind">{peak?.kind ?? "peak"}</p>

      <dl className="facts">
        <dt>Height</dt>
        <dd>
          {shown ? (
            <>
              {metres(shown.value)}
              {differ.length > 0 && <sup className="fn">1</sup>}
            </>
          ) : height !== null ? (
            metres(height)
          ) : (
            <span className="muted">No published height</span>
          )}
        </dd>
        {highestOf.length > 0 && (
          <>
            <dt>Highest point of</dt>
            <dd>
              {highestOf.map((r, i) => (
                <span key={r.id}>
                  {i > 0 && ", "}
                  <button className="link" onClick={() => onPick(r.id)}>
                    {displayName(r)}
                  </button>
                </span>
              ))}
            </dd>
          </>
        )}
        {chain.length > 0 && !highestOf.includes(chain[chain.length - 1]) && (
          <>
            <dt>Mountain range</dt>
            <dd>
              <button className="link" onClick={() => onPick(chain[chain.length - 1].id)}>
                {displayName(chain[chain.length - 1])}
              </button>
            </dd>
          </>
        )}
      </dl>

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
        {failed && (
          <p>
            This peak's full record could not be loaded: run the peak step for this map again
            (pipeline/features/peaks.py). The name and height above are from the map.
          </p>
        )}
        {peak?.notes?.map((n) => <p key={n}>{n}</p>)}
        {shown && differ.length > 0 && (
          <p>
            <sup>1</sup> {metres(shown.value)} from {SOURCE_NAMES[shown.source] ?? shown.source}; sources differ:{" "}
            {differ.map((h) => `${SOURCE_NAMES[h.source] ?? h.source} ${metres(h.value)}`).join(", ")}.
          </p>
        )}
        {!chain.length && <p>Not inside any range outline on this map.</p>}
        {region.peaks.note && <p>{region.peaks.note}</p>}
        <p>
          Peaks from GeoNames (CC BY 4.0), Wikidata and Natural Earth. The height shown is the first stated one
          in that order (Wikidata, then GeoNames, then Natural Earth) unless a reviewed fix chose another.
          {geonames && (
            <>
              {" "}
              GeoNames{" "}
              <a href={`https://www.geonames.org/${geonames}`} target="_blank" rel="noreferrer">
                {geonames}
              </a>
              .
            </>
          )}
          {wikidata && (
            <>
              {" "}
              Wikidata{" "}
              <a href={`https://www.wikidata.org/wiki/${wikidata}`} target="_blank" rel="noreferrer">
                {wikidata}
              </a>
              .
            </>
          )}
        </p>
      </footer>
    </aside>
  );
}
