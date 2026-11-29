import { useEffect, useRef, useState, type ReactNode } from "react";
import { ancestry, displayName, riverAncestry, terrainAncestry, type Region } from "./data";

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
  /** The continent switch, shown above everything else. */
  regionSwitch: ReactNode;
}

/** Every range in the region as an indented, foldable list; below it every river, with the drawn
 * rivers that flow into it nested underneath; then plains, plateaus and deserts, with the ones
 * inside the Sahara nested under it. */
export function Tree({ region, current, selected, colour, zoom, onPick, onFocus, onColour, onZoom, regionSwitch }: Props) {
  const [open, setOpen] = useState<Set<string>>(() => new Set());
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
    const onMap = colour && f.parent === current;
    return (
      <li key={id}>
        <div className={id === selected ? "row selected" : "row"}>
          {f.children.length > 0 ? (
            <button className="fold" onClick={() => toggle(id)} aria-expanded={isOpen}
              aria-label={`${isOpen ? "Collapse" : "Expand"} ${displayName(f)}`}>
              {isOpen ? "▾" : "▸"}
            </button>
          ) : (
            <span className="fold" />
          )}
          <button className="name" onClick={() => onPick(id)} onDoubleClick={() => onFocus(id)}>
            {onMap && <span className="swatch" style={{ background: f.display?.fill }} />}
            {displayName(f)}
          </button>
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
