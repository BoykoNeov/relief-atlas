import { useCallback, useEffect, useState } from "react";
import { loadRegion, type Region } from "./data";
import { REGION } from "./region";
import { MapView } from "./MapView";
import { Panel } from "./Panel";
import { Tree } from "./Tree";

export function App() {
  const [region, setRegion] = useState<Region | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState("");
  const [selected, setSelected] = useState("");
  const [colour, setColour] = useState(true);
  const [zoom, setZoom] = useState(true); // move the map to each newly picked feature

  useEffect(() => {
    // Only the latest load counts (StrictMode runs this effect twice in dev).
    let cancelled = false;
    loadRegion(REGION)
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

  if (error) return <p className="error">{error}</p>;
  if (!region) return <p className="loading">Loading…</p>;
  return (
    <div className="app">
      <Tree region={region} current={current} selected={selected} colour={colour} zoom={zoom} onPick={pick}
        onColour={setColour} onZoom={setZoom} />
      <MapView region={region} current={current} selected={selected} colour={colour} zoom={zoom} onPick={pick} />
      <Panel region={region} selected={selected} onPick={pick} />
    </div>
  );
}
