import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { ancestry, displayName, riverAncestry, terrainAncestry, type Region } from "./data";
import { drawable, maxDepth, rangesToDepth } from "./shown";

interface Props {
  region: Region;
  current: string; // its sub-ranges are the ones drawn on the map
  selected: string;
  colour: boolean;
  zoom: boolean;
  onPick: (id: string) => void;
  /** A row double-clicked: its feature is framed and centred on the map. */
  onFocus: (id: string) => void;
  onColour: (on: boolean) => void;
  onZoom: (on: boolean) => void;
  /** Ranges ticked to stay on the map, coloured and named, at any levels (app/src/shown.ts). */
  shown: ReadonlySet<string>;
  onShown: (ids: Set<string>) => void;
  /** The continent switch, shown above everything else. */
  regionSwitch: ReactNode;
}

/** Every range in the region as an indented, foldable list; below it every river, with the drawn
 * rivers that flow into it nested underneath; then plains, plateaus and deserts, with the ones
 * inside the Sahara nested under it. */
export function Tree({ region, current, selected, colour, zoom, onPick, onFocus, onColour, onZoom, shown, onShown, regionSwitch }: Props) {
  const [open, setOpen] = useState<Set<string>>(() => new Set());
  // "Show every range down to level N": one button per level of the list below its top entry.
  const levels = useMemo(() => {
    const deepest = maxDepth(region);
    return Array.from({ length: deepest }, (_, i) => rangesToDepth(region, i + 1));
  }, [region]);
  const sameAs = (ids: string[]) => ids.length === shown.size && ids.every((id) => shown.has(id));
  const tick = (id: string, on: boolean) => {
    const next = new Set(shown);
    if (on) next.add(id);
    else next.delete(id);
    onShown(next);
  };
  // A range's sub-ranges on the map: all of them shown, else none of them after a click.
  const subRanges = (id: string) => (region.byId.get(id)?.children ?? []).filter((c) => drawable(region, c));
  const allShown = (ids: string[]) => ids.length > 0 && ids.every((c) => shown.has(c));
  const toggleSubRanges = (id: string) => {
    const ids = subRanges(id);
    const next = new Set(shown);
    if (allShown(ids)) ids.forEach((c) => next.delete(c));
    else ids.forEach((c) => next.add(c));
    onShown(next);
  };
  const list = useRef<HTMLUListElement>(null);

  // Unfold the path to the selected range, and the range itself, whether it was picked here or on the map;
  // for a peak, the path to its range.
  useEffect(() => {
    const peakRange = region.peakPointById.get(selected)?.[7];
    const path = peakRange
      ? ancestry(region.byId, peakRange)
      : region.riverById.has(selected)
      ? riverAncestry(region.riverById, selected)
      : region.terrainById.has(selected)
        ? terrainAncestry(region.terrainById, selected)
        : ancestry(region.byId, selected);
    setOpen((prev) => new Set([...prev, ...path.map((a) => a.id)]));
  }, [region, selected]);

  // Scroll to a newly selected row once it exists (it appears after its path unfolds), but not
  // when a branch is folded by hand: the row under the cursor must not slide away.
  const scrolledTo = useRef("");
  useEffect(() => {
    const row = list.current?.querySelector(".selected");
    if (!row || scrolledTo.current === selected) return;
    row.scrollIntoView({ block: "nearest" });
    scrolledTo.current = selected;
  }, [selected, open]);

  const toggle = (id: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  const node = (id: string) => {
    const f = region.byId.get(id);
    if (!f?.in_region) return null;
    const isOpen = open.has(id);
    const ticked = shown.has(id);
    const onMap = ticked || (colour && f.parent === current);
    const name = displayName(f);
    const subs = f.children.length > 0 ? subRanges(id) : [];
    const subsOn = allShown(subs);
    return (
      <li key={id}>
        <div className={id === selected ? "row selected" : "row"}>
          {f.children.length > 0 ? (
            <button className="fold" onClick={() => toggle(id)} aria-expanded={isOpen}
              aria-label={`${isOpen ? "Collapse" : "Expand"} ${name}`}>
              {isOpen ? "▾" : "▸"}
            </button>
          ) : (
            <span className="fold" />
          )}
          {drawable(region, id) ? (
            <input type="checkbox" className="show" checked={ticked} onChange={(e) => tick(id, e.target.checked)}
              title="Keep on the map, coloured and named" aria-label={`Keep ${name} on the map`} />
          ) : (
            <span className="show" />
          )}
          <button className="name" onClick={() => onPick(id)} onDoubleClick={() => onFocus(id)}>
            {onMap && <span className="swatch" style={{ background: f.display?.fill }} />}
            {name}
          </button>
          {subs.length > 0 && (
            <button className={subsOn ? "subs on" : "subs"} onClick={() => toggleSubRanges(id)}
              title={subsOn ? "Take its sub-ranges off the map" : "Keep all its sub-ranges on the map"}
              aria-pressed={subsOn} aria-label={`Keep the sub-ranges of ${name} on the map`}>
              ▦
            </button>
          )}
        </div>
        {isOpen && f.children.length > 0 && <ul>{f.children.map(node)}</ul>}
      </li>
    );
  };

  const riverNode = (id: string) => {
    const r = region.riverById.get(id);
    if (!r) return null;
    const isOpen = open.has(id);
    return (
      <li key={id}>
        <div className={id === selected ? "row selected" : "row"}>
          {r.children.length > 0 ? (
            <button className="fold" onClick={() => toggle(id)} aria-expanded={isOpen}
              aria-label={`${isOpen ? "Collapse" : "Expand"} ${r.name}`}>
              {isOpen ? "▾" : "▸"}
            </button>
          ) : (
            <span className="fold" />
          )}
          <button className="name" onClick={() => onPick(id)} onDoubleClick={() => onFocus(id)}>
            <span className="river-swatch" />
            {r.name}
          </button>
        </div>
        {isOpen && r.children.length > 0 && <ul>{r.children.map(riverNode)}</ul>}
      </li>
    );
  };
  const terrainNode = (id: string) => {
    const t = region.terrainById.get(id);
    if (!t) return null;
    const isOpen = open.has(id);
    return (
      <li key={id}>
        <div className={id === selected ? "row selected" : "row"}>
          {t.children.length > 0 ? (
            <button className="fold" onClick={() => toggle(id)} aria-expanded={isOpen}
              aria-label={`${isOpen ? "Collapse" : "Expand"} ${t.name}`}>
              {isOpen ? "▾" : "▸"}
            </button>
          ) : (
            <span className="fold" />
          )}
          <button className="name" onClick={() => onPick(id)} onDoubleClick={() => onFocus(id)}>
            <span className={t.outline ? "terrain-swatch" : "terrain-swatch point"} />
            {t.name}
          </button>
        </div>
        {isOpen && t.children.length > 0 && <ul>{byName(t.children).map(terrainNode)}</ul>}
      </li>
    );
  };
  const byName = (ids: string[]) =>
    [...ids].sort((a, b) => region.terrainById.get(a)!.name.localeCompare(region.terrainById.get(b)!.name, "en"));
  const topTerrain = byName(
    region.terrain.features.filter((t) => !t.parent || !region.terrainById.has(t.parent)).map((t) => t.id),
  );

  const topRivers = region.rivers.rivers
    .filter((r) => !r.parent || !region.riverById.has(r.parent))
    .sort((a, b) => a.name.localeCompare(b.name, "en"))
    .map((r) => r.id);

  return (
    <nav className="tree" aria-label="Mountain ranges, rivers, plains, plateaus and deserts">
      {regionSwitch}
      {/* Applies to every kind of feature, so it sits above the first heading. */}
      <label className="switch">
        <input type="checkbox" checked={zoom} onChange={(e) => onZoom(e.target.checked)} />
        Zoom to selected feature
      </label>
      <h2>Mountain ranges</h2>
      <label className="switch">
        <input type="checkbox" checked={colour} onChange={(e) => onColour(e.target.checked)} />
        Colour and label subdivisions
      </label>
      {levels.length > 0 && (
        <div className="levels" role="group" aria-label="Keep every range down to a level on the map">
          <span className="levels-label">Show to level</span>
          {levels.map((ids, i) => (
            <button key={i} className={shown.size > 0 && sameAs(ids) ? "level on" : "level"} onClick={() => onShown(new Set(ids))}
              title={`Every range down to level ${i + 1} of the list (${ids.length.toLocaleString("en-GB")} ranges), coloured and named`}>
              {i + 1}
            </button>
          ))}
          <button className="level clear" onClick={() => onShown(new Set())} disabled={shown.size === 0}
            title="Take every ticked range off the map">
            Clear
          </button>
          {shown.size > 0 && <span className="levels-count">{shown.size.toLocaleString("en-GB")} shown</span>}
        </div>
      )}
      <ul ref={list}>
        {node(region.index.root)}
        <li className="group">
          <h2>Rivers</h2>
          <ul className="flat">{topRivers.map(riverNode)}</ul>
        </li>
        <li className="group">
          <h2>Plains, plateaus, deserts</h2>
          <ul className="flat">{topTerrain.map(terrainNode)}</ul>
        </li>
      </ul>
    </nav>
  );
}
