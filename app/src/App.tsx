import { useCallback, useEffect, useState } from "react";
import { loadRegion, type Region } from "./data";
import { REGIONS, storedRegion, storeRegion, type RegionId } from "./region";
import { MapView, type FocusRequest } from "./MapView";
import { Panel } from "./Panel";
import { QuizPanel, QuizSide } from "./QuizPanel";
import { storedKind, storeKind, storedScope, storeScope, useQuiz, type QuizKind, type QuizScope } from "./quiz";
import { Tree } from "./Tree";
import { storedShown, storeShown } from "./shown";

type Mode = "explore" | "quiz";

// Quiz mode shows none of the ranges ticked in Explore: their names and colours could give answers away.
const NONE: ReadonlySet<string> = new Set();

const ZOOM_KEY = "relief-atlas.zoom";

/** Whether the map moves to each newly picked feature: as last set in this browser, else off. */
function storedZoom(): boolean {
  try {
    return localStorage.getItem(ZOOM_KEY) === "on";
  } catch {
    return false; // storage blocked: off
  }
}

function storeZoom(on: boolean): void {
  try {
    localStorage.setItem(ZOOM_KEY, on ? "on" : "off");
  } catch {
    // storage blocked: the choice lasts until the page is reloaded
  }
}

export function App() {
  const [regionId, setRegionId] = useState<RegionId>(storedRegion);
  const [region, setRegion] = useState<Region | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [current, setCurrent] = useState("");
  const [selected, setSelected] = useState("");
  const [zoom, setZoom] = useState(storedZoom); // move the map to each newly picked feature
  const [focus, setFocus] = useState<FocusRequest | null>(null); // a list row double-clicked
  // Ranges ticked to stay on the map, coloured and named, at any levels (app/src/shown.ts).
  const [shown, setShown] = useState<Set<string>>(() => new Set());
  // Quiz mode (ADR 0017): the set is the sub-ranges of one range, at first the one being explored.
  const [mode, setMode] = useState<Mode>("explore");
  const [quizSet, setQuizSet] = useState("");
  const [quizKind, setQuizKind] = useState<QuizKind>(storedKind); // stage 2: or "Name the highlighted range"
  const [quizScope, setQuizScope] = useState<QuizScope>(storedScope); // stage 3: or the best-known only
  const quiz = useQuiz(region, quizSet, quizKind, quizScope);

  useEffect(() => {
    // Only the latest load counts (StrictMode runs this effect twice in dev; a second switch may
    // come before the first continent has loaded).
    let cancelled = false;
    setRegion(null);
    setError(null);
    setFocus(null);
    loadRegion(regionId)
      .then((r) => {
        if (cancelled) return;
        setRegion(r);
        setCurrent(r.index.root);
        setSelected(r.index.root);
        setShown(storedShown(r));
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [regionId]);

  const switchRegion = useCallback((id: RegionId) => {
    storeRegion(id);
    setRegionId(id);
    setMode("explore");
  }, []);

  const switchKind = useCallback((kind: QuizKind) => {
    storeKind(kind);
    setQuizKind(kind); // a new round starts (useQuiz)
  }, []);

  const switchScope = useCallback((scope: QuizScope) => {
    storeScope(scope);
    setQuizScope(scope); // a new round starts (useQuiz)
  }, []);

  const changeShown = useCallback((ids: Set<string>) => {
    if (region) storeShown(region, ids);
    setShown(ids);
  }, [region]);

  const switchZoom = useCallback((on: boolean) => {
    storeZoom(on);
    setZoom(on);
  }, []);

  const switchMode = useCallback((to: Mode) => {
    if (to === "quiz") {
      setQuizSet(current);
      quiz.restart(); // a new round even on the set left last time (a new set starts its own anyway)
    } else {
      // Back to exploring where the quiz was.
      setCurrent(quizSet);
      setSelected(quizSet);
    }
    setMode(to);
  }, [current, quizSet, quiz.restart]);

  // A range with sub-ranges is drilled into; a leaf is selected while its siblings stay drawn.
  // A river, plain, plateau, desert or peak is selected without changing the ranges drawn.
  const pick = useCallback(
    (id: string) => {
      if (region?.riverById.has(id) || region?.terrainById.has(id) || region?.peakPointById.has(id)) {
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

  // A row of the list double-clicked: select it, as a click does, and frame and centre it on the map
  // even with "Zoom to selected feature" off.
  const focusOn = useCallback(
    (id: string) => {
      pick(id);
      setFocus({ id });
    },
    [pick],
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
  const top = (
    <>
      <RegionSwitch value={regionId} onChange={switchRegion} />
      <ModeSwitch value={mode} onChange={switchMode} />
      <p className="version">Version {__APP_VERSION__}</p>
    </>
  );
  if (mode === "quiz") {
    // The map stays mounted (same place in the tree), so the view is kept between modes.
    // A name chosen by mistake is outlined only when its range is drawn (it may be from a sibling set).
    const a = quiz.answer;
    const wrong = a && !a.right && region.byId.get(a.clicked)?.parent === quizSet ? a.clicked : null;
    const ask = quiz.kind === "name" ? quiz.target : null;
    return (
      <div className="app">
        <QuizSide region={region} setId={quizSet} kind={quizKind} scope={quizScope} onSet={setQuizSet} onScope={switchScope} top={top} />
        <MapView region={region} current={quizSet} selected={quizSet} colour={false} shown={NONE} zoom={zoom} onPick={quiz.click}
          quiz={{ right: a ? quiz.target : null, wrong, ask }} />
        <QuizPanel region={region} quiz={quiz} onKind={switchKind} onScope={switchScope} onExit={() => switchMode("explore")} />
      </div>
    );
  }
  return (
    <div className="app">
      <Tree key={regionId} region={region} selected={selected} zoom={zoom} onPick={pick}
        onFocus={focusOn} onZoom={switchZoom} shown={shown} onShown={changeShown} regionSwitch={top} />
      {/* Only the ticked ranges are coloured and named (the level buttons and tick boxes in the list). */}
      <MapView region={region} current={current} selected={selected} colour={false} shown={shown} zoom={zoom} focus={focus}
        onPick={pick} quiz={null} />
      <Panel region={region} selected={selected} onPick={pick} />
    </div>
  );
}

/** Explore the map, or be quizzed on the ranges drawn at the level being explored. */
function ModeSwitch({ value, onChange }: { value: Mode; onChange: (m: Mode) => void }) {
  const modes: [Mode, string][] = [["explore", "Explore"], ["quiz", "Quiz"]];
  return (
    <div className="region-switch two" role="radiogroup" aria-label="Mode">
      {modes.map(([m, label]) => (
        <button key={m} role="radio" aria-checked={m === value} className={m === value ? "option on" : "option"}
          onClick={() => m !== value && onChange(m)}>
          {label}
        </button>
      ))}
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
