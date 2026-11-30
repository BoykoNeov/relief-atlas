import { Fragment } from "react";
import {
  ancestry,
  displayName,
  hasSoiusaChildren,
  heightDisagreement,
  mappedArea,
  peakHeight,
  peakName,
  SOURCE_NAMES,
  TERRAIN_KINDS,
  type Feature,
  type Peak,
  type Region,
} from "./data";
import { PeakPanel } from "./PeakPanel";
import { RiverPanel } from "./RiverPanel";
import { TerrainPanel } from "./TerrainPanel";

interface Props {
  region: Region;
  selected: string;
  onPick: (id: string) => void;
}

const LANGS: Record<string, string> = {
  fr: "French", de: "German", es: "Spanish", pt: "Portuguese", ru: "Russian", zh: "Chinese", ar: "Arabic",
  it: "Italian", lld: "Ladin", sl: "Slovene",
};
// SOIUSA's levels (ADR 0018), as the panel names them.
const SOIUSA_KINDS = { supergroup: "Mountain group (SOIUSA supergroup)", group: "Mountain group (SOIUSA group)" };

const km2 = (v: number) => `${Math.round(v).toLocaleString("en-GB")} km²`;
const metres = (v: number) => `${v.toLocaleString("en-GB")} m`;
const count = (v: number) => v.toLocaleString("en-GB");

export function Panel({ region, selected, onPick }: Props) {
  const river = region.riverById.get(selected);
  if (river) return <RiverPanel region={region} river={river} onPick={onPick} />;
  const terrain = region.terrainById.get(selected);
  if (terrain) return <TerrainPanel region={region} terrain={terrain} onPick={onPick} />;
  const peakPoint = region.peakPointById.get(selected);
  if (peakPoint) return <PeakPanel key={selected} region={region} point={peakPoint} onPick={onPick} />;
  const f = region.byId.get(selected);
  if (!f) return <aside className="panel" />;
  const isRegion = f.type === "region";
  const chain = ancestry(region.byId, f.id);
  const area = mappedArea(f);
  const children = f.children.map((c) => region.byId.get(c)).filter((c): c is Feature => !!c);
  const otherNames = Object.entries(f.names).filter(([lang, n]) => lang !== "en" && n !== f.name);
  const alsoTerrain = region.terrainByRange.get(f.id) ?? [];
  const peakInfo = region.peaks.ranges[f.id];
  const top = (peakInfo?.highest_peaks ?? []).map((id) => region.peakById.get(id)).filter((p): p is Peak => !!p);
  const highest = top[0];
  // Every shown height whose sources disagree gets a numbered note (ADR 0007).
  const noted = top.filter((p) => heightDisagreement(p).length > 0);
  // A listed peak beyond the map's edge (south of 85° S, ADR 0016) is not on the map, so not picked.
  const drawn = (p: Peak) => region.peakPointById.has(p.id);
  const mark = (p: Peak) => {
    const n = noted.indexOf(p) + 1;
    return n > 0 && <sup className="fn">{n}</sup>;
  };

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
        {/* Natural Earth's ranges (Antarctica, ADR 0016) have no GMBA kind: the line was left empty. */}
        {isRegion
          ? "All mountain ranges on this map"
          : f.soiusa_kind ? SOIUSA_KINDS[f.soiusa_kind] : f.gmba_kind ?? "Mountain range"}
        {f.support === "unnamed" && " · area not covered by a named sub-range"}
      </p>
      {f.name_checked === false && (
        <p className="kind muted">SOIUSA's Italian name, not yet checked: not asked in the quiz</p>
      )}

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
                  {drawn(highest) ? (
                    <button className="link" onClick={() => onPick(highest.id)}>
                      {peakName(highest)}
                    </button>
                  ) : (
                    peakName(highest)
                  )}
                  , {metres(peakHeight(highest)!.value)}
                  {mark(highest)}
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
        {alsoTerrain.map((t) => (
          <Fragment key={t.id}>
            <dt>Also a {TERRAIN_KINDS[t.type]}</dt>
            <dd>
              <button className="link" onClick={() => onPick(t.id)}>
                {t.name}
              </button>
              <span className="muted"> · {t.outline ? "approximate extent" : "location only"}</span>
            </dd>
          </Fragment>
        ))}
        {f.countries.length > 0 && (
          <>
            <dt>Countries</dt>
            <dd>{f.countries.join(", ")}</dd>
          </>
        )}
      </dl>

      {children.length > 0 && (
        <section>
          <h2>
            {isRegion || children[0].soiusa_kind ? "Mountain groups" : "Sub-ranges"} ({children.length})
          </h2>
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
                {drawn(p) ? (
                  <button onClick={() => onPick(p.id)}>
                    <span>{peakName(p)}</span>
                    <span className="num">
                      {metres(peakHeight(p)!.value)}
                      {mark(p)}
                    </span>
                  </button>
                ) : (
                  <div className="row-plain">
                    <span>{peakName(p)}</span>
                    <span className="num">
                      {metres(peakHeight(p)!.value)}
                      {mark(p)}
                    </span>
                  </div>
                )}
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
        {f.claims?.map((c) => <p key={c}>{c}</p>)}
        {[...new Set(top.flatMap((p) => p.notes ?? []))].map((n) => (
          <p key={n}>{n}</p>
        ))}
        {noted.map((p, i) => (
          <p key={p.id}>
            <sup>{i + 1}</sup> {peakName(p)}: {metres(peakHeight(p)!.value)} from {SOURCE_NAMES[peakHeight(p)!.source]};
            sources differ:{" "}
            {heightDisagreement(p)
              .map((h) => `${SOURCE_NAMES[h.source] ?? h.source} ${metres(h.value)}`)
              .join(", ")}
            .
          </p>
        ))}
        {peakInfo && (
          <p>
            Peaks from GeoNames (CC BY 4.0), Wikidata and Natural Earth. The highest point is the highest named
            peak inside the outline with a published height, not the highest cell of an elevation model.
            {region.peaks.note && <> {region.peaks.note}</>}
          </p>
        )}
        {isRegion ? (
          f.note
        ) : (
          <>
            {f.note && <p>{f.note}</p>}
            {f.source_ids.soiusa ? (
              <>
                Outline of SOIUSA {f.soiusa_kind} {f.source_ids.soiusa}, the standard division of the Alps (Sergio
                Marazzi et al., 2005), digitised by Arpa Piemonte (CC BY 4.0). It can reach beyond the GMBA range
                above it, and its sibling groups need not fill that range, so areas do not add up to the
                range&apos;s. Mapped area is computed from the outline.
              </>
            ) : f.source_ids.natural_earth ? (
              <>
                Rough outline from Natural Earth (ID {f.source_ids.natural_earth.join(", ")}): the GMBA mountain
                inventory used on the other maps does not cover Antarctica. Natural Earth outlines only
                a few named parts of a range, so its sub-ranges do not fill it. The map ends at 85° S; mapped area
                is computed from the whole outline.
              </>
            ) : (
              <>
                Outline from GMBA Mountain Inventory v2 (ID {f.source_ids.gmba}). GMBA draws range borders along
                rivers and valleys, which can differ from textbook maps. Mapped area is computed from the outline.
                {hasSoiusaChildren(region, f) && (
                  <>
                    {" "}Its mountain groups are SOIUSA&apos;s (Sergio Marazzi et al., 2005), outlined by Arpa
                    Piemonte: they do not follow this range&apos;s edge exactly, which the thin dashed line marks.
                  </>
                )}
              </>
            )}
          </>
        )}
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
