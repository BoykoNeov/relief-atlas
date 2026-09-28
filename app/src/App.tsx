import { useCallback, useEffect, useState } from "react";
import { loadRegion, type Region } from "./data";
import { REGIONS, storedRegion, storeRegion, type RegionId } from "./region";
import { MapView } from "./MapView";
import { Panel } from "./Panel";
import { Tree } from "./Tree";

export function App() {
  const [regionId, setRegionId] = useState<RegionId>(storedRegion);
  const [region, setRegion] = useState<Region | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState("");
  const [selected, setSelected] = useState("");
  const [colour, setColour] = useState(true);
  const [zoom, setZoom] = useState(true); // move the map to each newly picked feature

  useEffect(() => {
    // Only the latest load counts (StrictMode runs this effect twice in dev; a second switch may
    // come before the first continent has loaded).
    let cancelled = false;
    setRegion(null);
    setError(null);
    loadRegion(regionId)
      .then((r) => {
        if (cancelled) return;
        setRegion(r);
        setCurrent(r.index.root);
        setSelected(r.index.root);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [regionId]);

  const switchRegion = useCallback((id: RegionId) => {
    storeRegion(id);
    setRegionId(id);
  }, []);

  // A range with sub-ranges is drilled into; a leaf is selected while its siblings stay drawn.
  // A river, plain, plateau or desert is selected without changing the ranges drawn.
  const pick = useCallback(
    (id: string) => {
      if (region?.riverById.has(id) || region?.terrainById.has(id)) {
        setSelected(id);
        return;
      }
      const f = region?.byId.get(id);
      if (!f || !f.in_region) return;
      if (f.children.length > 0) setCurrent(id);
      else if (f.parent) setCurrent(f.parent);
      setSelected(id);
    },
    [region],
  );

  const name = REGIONS.find((r) => r.id === regionId)?.name;
  if (error || !region) {
    return (
      <div className="status">
        <RegionSwitch value={regionId} onChange={switchRegion} />
        {error ? <p className="error">{error}</p> : <p className="loading">Loading {name}…</p>}
      </div>
    );
  }
  return (
    <div className="app">
      <Tree key={regionId} region={region} current={current} selected={selected} colour={colour} zoom={zoom} onPick={pick}
        onColour={setColour} onZoom={setZoom}
        regionSwitch={<RegionSwitch value={regionId} onChange={switchRegion} />} />
      <MapView region={region} current={current} selected={selected} colour={colour} zoom={zoom} onPick={pick} />
      <Panel region={region} selected={selected} onPick={pick} />
    </div>
  );
}

/** Africa / Asia: which continent's map is shown. */
function RegionSwitch({ value, onChange }: { value: RegionId; onChange: (id: RegionId) => void }) {
  return (
    <div className="region-switch" role="radiogroup" aria-label="Continent">
      {REGIONS.map((r) => (
        <button key={r.id} role="radio" aria-checked={r.id === value} className={r.id === value ? "option on" : "option"}
          onClick={() => r.id !== value && onChange(r.id)}>
          {r.name}
        </button>
      ))}
    </div>
  );
}
