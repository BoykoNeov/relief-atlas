// Quiz mode, stage 1 (ADR 0017): "Click the range" on one drill-down level at a time. A set is the
// sub-ranges of one range (or of the map's top entry): the outlines the map draws at that level. A
// round asks each of them once, in random order; one missed comes up again a few questions later,
// and the round ends when each has been clicked right once. Progress per set is kept in this
// browser only (a private, single-user app; CLAUDE.md).

import { useCallback, useEffect, useState } from "react";
import type { Feature, Region } from "./data";

/** Questions until a missed range is asked again. */
const ASK_AGAIN_AFTER = 3;
const STORE_KEY = "relief-atlas.quiz";

/** The ranges of a set that can be asked fairly: named, in the region, and not GMBA's filler for the
 * area no named sub-range covers. */
export function askable(region: Region, setId: string): Feature[] {
  return (region.byId.get(setId)?.children ?? [])
    .map((id) => region.byId.get(id))
    .filter((f): f is Feature => !!f && f.in_region && !!f.name && f.support !== "unnamed");
}

/** A set needs two ranges or more: with one, the question answers itself. */
export const MIN_SET = 2;

export interface SetProgress {
  /** Rounds finished. */
  rounds: number;
  /** Most ranges clicked right first time in one round, and the set's size then. */
  best: number;
  size: number;
  /** Date of the last finished round, YYYY-MM-DD. */
  last: string;
}

type Store = Record<string, SetProgress>;

const key = (region: string, setId: string) => `${region}/${setId}`;

function readStore(): Store {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    const store = raw ? (JSON.parse(raw) as unknown) : {};
    return store && typeof store === "object" ? (store as Store) : {};
  } catch {
    return {}; // storage blocked or unreadable: no progress shown
  }
}

export function progressOf(region: string, setId: string): SetProgress | undefined {
  return readStore()[key(region, setId)];
}

function recordRound(region: string, setId: string, firstTry: number, size: number): SetProgress {
  const store = readStore();
  const was = store[key(region, setId)];
  // A set's size changes only when the pipeline is re-run; a best score from another size is not comparable.
  const best = was && was.size === size ? Math.max(was.best, firstTry) : firstTry;
  const now = { rounds: (was?.rounds ?? 0) + 1, best, size, last: new Date().toISOString().slice(0, 10) };
  store[key(region, setId)] = now;
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(store));
  } catch {
    // storage blocked: the round counts until the page is reloaded
  }
  return now;
}

function shuffle<T>(items: T[]): T[] {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export interface Answer {
  /** The range clicked, and whether it was the one asked for. */
  clicked: string;
  right: boolean;
}

export interface Quiz {
  setId: string;
  /** Ranges in the set that can be asked. */
  size: number;
  /** The range asked for, or null once the round is over. */
  target: string | null;
  /** The answer to the current question, until the next one. */
  answer: Answer | null;
  /** Questions answered this round, and ranges missed at least once. */
  asked: number;
  missed: number;
  /** Ranges still to be clicked right this round, the current one included. */
  left: number;
  /** Set when the round is over: its result as stored. */
  finished: SetProgress | null;
  click: (id: string) => void;
  next: () => void;
  restart: () => void;
}

interface State {
  /** The region and set the round is for (a new one starts a render after the set changes). */
  of: string;
  queue: string[];
  missed: Set<string>;
  answer: Answer | null;
  asked: number;
}

const fresh = (of: string, ids: string[]): State => ({ of, queue: shuffle(ids), missed: new Set(), answer: null, asked: 0 });

/** One round of "Click the range" over a set; a new round starts when the set changes. Null while
 * the map loads. */
export function useQuiz(region: Region | null, setId: string): Quiz {
  const regionId = region?.index.region ?? "";
  const of = key(regionId, setId);
  const idsOf = (r: Region | null) => (r ? askable(r, setId).map((f) => f.id) : []);
  const [ids, setIds] = useState(() => idsOf(region));
  const [state, setState] = useState<State>(() => fresh(of, ids));
  const [finished, setFinished] = useState<SetProgress | null>(null);

  useEffect(() => {
    const next = idsOf(region);
    setIds(next);
    setState(fresh(of, next));
    setFinished(null);
  }, [region, setId]); // `of` and idsOf follow these two

  // The round is over: stored once, here, not in a state update (React may run those twice).
  const over = state.of === of && ids.length > 0 && state.queue.length === 0;
  const firstTry = ids.length - state.missed.size;
  useEffect(() => {
    if (over) setFinished(recordRound(regionId, setId, firstTry, ids.length));
  }, [over, regionId, setId, firstTry, ids.length]);

  const click = useCallback((id: string) => {
    setState((s) => {
      const target = s.queue[0];
      if (!target || s.answer || !region?.byId.has(id)) return s;
      const right = id === target;
      return {
        ...s,
        answer: { clicked: id, right },
        asked: s.asked + 1,
        missed: right ? s.missed : new Set([...s.missed, target]),
      };
    });
  }, [region]);

  const next = useCallback(() => {
    setState((s) => {
      if (!s.answer) return s;
      const [target, ...rest] = s.queue;
      const queue = s.answer.right
        ? rest
        : [...rest.slice(0, ASK_AGAIN_AFTER), target, ...rest.slice(ASK_AGAIN_AFTER)];
      return { ...s, queue, answer: null };
    });
  }, []);

  const restart = useCallback(() => {
    setState(fresh(of, ids));
    setFinished(null);
  }, [of, ids]);

  return {
    setId,
    size: ids.length,
    target: state.queue[0] ?? null,
    answer: state.answer,
    asked: state.asked,
    missed: state.missed.size,
    left: state.queue.length,
    finished,
    click,
    next,
    restart,
  };
}
