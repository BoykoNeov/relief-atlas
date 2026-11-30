// Quiz mode (ADR 0017) on one drill-down level at a time. A set is the sub-ranges of one range (or of
// the map's top entry): the outlines the map draws at that level. Two kinds of question: "Click the
// range" (stage 1) and "Name the highlighted range" (stage 2), four names to choose from. A round asks
// each range once, in random order after the ranges due for review; one missed comes up again a few
// questions later, and the round ends when each has been answered right once. Each range's memory is
// kept in Leitner boxes (stage 2), so ranges come back on later days. A round asks all of a set's
// ranges or its best-known only, and asks new ranges better known first (stage 3). Progress is kept in
// this browser only (a private, single-user app; CLAUDE.md).

import { useCallback, useEffect, useState } from "react";
import { displayName, mappedArea, type Feature, type Region } from "./data";

export type QuizKind = "click" | "name";
/** Which of a set's ranges a round asks (stage 3): the best-known only, or all of them. */
export type QuizScope = "known" | "all";

/** Questions until a missed range is asked again. */
const ASK_AGAIN_AFTER = 3;
/** Names to choose from in "Name the highlighted range", the right one included. */
const CHOICES = 4;
const STORE_KEY = "relief-atlas.quiz";
const KIND_KEY = "relief-atlas.quiz-kind";
const SCOPE_KEY = "relief-atlas.quiz-scope";
/** The store's format: 1 was a flat record of set progress (stage 1), with no version field. */
const VERSION = 2;
/** Leitner boxes (stage 2): days until a range in box 1, 2, … 5 is due again. A range answered right
 * moves up one box, one answered wrong goes back to box 1. */
const BOX_DAYS = [1, 2, 4, 8, 16];

/** The ranges of a set that can be asked fairly: named, in the region, and not GMBA's filler for the
 * area no named sub-range covers. */
export function askable(region: Region, setId: string): Feature[] {
  return (region.byId.get(setId)?.children ?? [])
    .map((id) => region.byId.get(id))
    // SOIUSA's units under unchecked Italian names are left out (ADR 0018).
    .filter((f): f is Feature => !!f && f.in_region && !!f.name && f.support !== "unnamed" && f.name_checked !== false);
}

/** A set needs two ranges or more: with one, the question answers itself. */
export const MIN_SET = 2;

/** Better known first: by importance (pipeline/features/range_tiers.py), then by mapped area. */
function byFame(a: Feature, b: Feature): number {
  return (b.importance ?? -1) - (a.importance ?? -1) || (mappedArea(b)?.value ?? 0) - (mappedArea(a)?.value ?? 0);
}

/** The ranges a round over a set asks (stage 3). "All ranges": every askable one. "Best-known only":
 * those of tier 1 or 2; where fewer than two are, the better-known half of the set (at least two), by
 * importance, which holds any tier-1 or tier-2 range, as tiers are cut from the same count. */
export function rangesOf(region: Region, setId: string, scope: QuizScope): Feature[] {
  const all = askable(region, setId);
  if (scope === "all" || all.length <= MIN_SET) return all;
  const known = all.filter((f) => f.tier === 1 || f.tier === 2);
  if (known.length >= MIN_SET) return known;
  return [...all].sort(byFame).slice(0, Math.max(MIN_SET, Math.ceil(all.length / 2)));
}

export interface SetProgress {
  /** Rounds finished. */
  rounds: number;
  /** Most ranges answered right first time in one round, and the set's size then. */
  best: number;
  size: number;
  /** Date of the last finished round, YYYY-MM-DD. */
  last: string;
}

/** A range's memory: its Leitner box (1 to 5) and the day it is due again, YYYY-MM-DD (local). */
export interface Card {
  box: number;
  due: string;
}

/** Where a set's progress is kept for a kind of question and a scope: "All ranges" under the kind, as
 * before stage 3; "Best-known only" under "<kind>-known", so the two never overwrite each other's best
 * round (it is reset when the set's size changes, and the two sizes differ). */
type ProgressKey = QuizKind | `${QuizKind}-known`;
const progressKey = (kind: QuizKind, scope: QuizScope): ProgressKey => (scope === "all" ? kind : `${kind}-known`);

interface Store {
  version: typeof VERSION;
  /** Per map and set ("africa/f0…"), the progress of each kind of question and scope. */
  sets: Record<string, Partial<Record<ProgressKey, SetProgress>>>;
  /** Per map and range ("africa/f0…"): internal IDs are stable (ADR 0004). */
  ranges: Record<string, Card>;
}

const key = (region: string, id: string) => `${region}/${id}`;
const empty = (): Store => ({ version: VERSION, sets: {}, ranges: {} });

/** The store, or null when it cannot be read: storage blocked, or a value this code does not know
 * (unreadable, or from a later version), which must not be written over. A stage-1 value (set
 * progress by "region/set", no version) is read as the progress of "Click the range". */
function readStore(): Store | null {
  let raw: string | null;
  try {
    raw = localStorage.getItem(STORE_KEY);
  } catch {
    return null; // storage blocked: no progress shown or kept
  }
  if (!raw) return empty();
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const v = value as Record<string, unknown>;
  if (v.version === VERSION) return value as Store;
  if ("version" in v) return null;
  const store = empty();
  for (const [k, p] of Object.entries(v)) {
    if (p && typeof p === "object" && "rounds" in p) store.sets[k] = { click: p as SetProgress };
  }
  return store;
}

/** Change the store and write it back; nothing is written when it cannot be read (see readStore). */
function updateStore(change: (s: Store) => void): void {
  const store = readStore();
  if (!store) return;
  change(store);
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(store));
  } catch {
    // storage blocked: the answer counts until the page is reloaded
  }
}

/** Today in this computer's time zone, YYYY-MM-DD (a day starts at local midnight, not UTC's). */
export function today(): string {
  return dayString(new Date());
}

function dayString(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function addDays(day: string, days: number): string {
  const [y, m, d] = day.split("-").map(Number);
  return dayString(new Date(y, m - 1, d + days));
}

export function progressOf(region: string, setId: string, kind: QuizKind, scope: QuizScope): SetProgress | undefined {
  return readStore()?.sets[key(region, setId)]?.[progressKey(kind, scope)];
}

/** What spaced repetition knows of a set's ranges: how many are due today (seen before and due on or
 * before today), never asked, and the next day any of the others is due, with how many. */
export interface SetMemory {
  due: number;
  fresh: number;
  next: { day: string; count: number } | null;
}

export function memoryOf(region: Region, setId: string, scope: QuizScope): SetMemory {
  const cards = readStore()?.ranges ?? {};
  const now = today();
  const memory: SetMemory = { due: 0, fresh: 0, next: null };
  for (const f of rangesOf(region, setId, scope)) {
    const card = cards[key(region.index.region, f.id)];
    if (!card) memory.fresh++;
    else if (card.due <= now) memory.due++;
    else if (!memory.next || card.due < memory.next.day) memory.next = { day: card.due, count: 1 };
    else if (card.due === memory.next.day) memory.next.count++;
  }
  return memory;
}

/** Sets on this map with ranges due today among those the scope asks, most due first: spaced
 * repetition is per range, so the ranges to review can be in any set. */
export function dueSets(region: Region, scope: QuizScope): { id: string; due: number }[] {
  const cards = readStore()?.ranges ?? {};
  const now = today();
  const prefix = key(region.index.region, "");
  const count = new Map<string, number>();
  const asked = new Map<string, Set<string>>(); // per set, the ranges its rounds ask
  for (const [k, card] of Object.entries(cards)) {
    if (!k.startsWith(prefix) || card.due > now) continue;
    const f = region.byId.get(k.slice(prefix.length));
    if (!f?.parent) continue;
    let ids = asked.get(f.parent);
    if (!ids) asked.set(f.parent, (ids = new Set(rangesOf(region, f.parent, scope).map((r) => r.id))));
    if (ids.has(f.id)) count.set(f.parent, (count.get(f.parent) ?? 0) + 1);
  }
  return [...count]
    .filter(([id]) => askable(region, id).length >= MIN_SET)
    .map(([id, due]) => ({ id, due }))
    .sort((a, b) => b.due - a.due);
}

/** A range's first answer in a round, in Leitner boxes: right moves it up one box when it was due
 * (or never asked; a right answer before its day leaves it where it is), wrong puts it back in box 1. */
function recordAnswer(region: string, id: string, right: boolean): void {
  updateStore((s) => {
    const was = s.ranges[key(region, id)];
    const now = today();
    if (right && was && was.due > now) return;
    const box = right ? Math.min(BOX_DAYS.length, (was?.box ?? 1) + 1) : 1;
    s.ranges[key(region, id)] = { box, due: addDays(now, BOX_DAYS[box - 1]) };
  });
}

function recordRound(region: string, setId: string, kind: QuizKind, scope: QuizScope, firstTry: number,
  size: number): SetProgress {
  const was = progressOf(region, setId, kind, scope);
  // A set's size changes only when the pipeline is re-run; a best score from another size is not comparable.
  const best = was && was.size === size ? Math.max(was.best, firstTry) : firstTry;
  const now = { rounds: (was?.rounds ?? 0) + 1, best, size, last: today() };
  updateStore((s) => {
    s.sets[key(region, setId)] = { ...s.sets[key(region, setId)], [progressKey(kind, scope)]: now };
  });
  return now;
}

/** The kind of question last chosen in this browser, else "Click the range". */
export function storedKind(): QuizKind {
  try {
    return localStorage.getItem(KIND_KEY) === "name" ? "name" : "click";
  } catch {
    return "click"; // storage blocked
  }
}

export function storeKind(kind: QuizKind): void {
  try {
    localStorage.setItem(KIND_KEY, kind);
  } catch {
    // storage blocked: the choice lasts until the page is reloaded
  }
}

/** The scope last chosen in this browser, else "All ranges" (as before stage 3). */
export function storedScope(): QuizScope {
  try {
    return localStorage.getItem(SCOPE_KEY) === "known" ? "known" : "all";
  } catch {
    return "all"; // storage blocked
  }
}

export function storeScope(scope: QuizScope): void {
  try {
    localStorage.setItem(SCOPE_KEY, scope);
  } catch {
    // storage blocked: the choice lasts until the page is reloaded
  }
}

function shuffle<T>(items: T[]): T[] {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/** A round's order: the ranges due for review first, shuffled; then those never asked, better known
 * first (stage 3), so a new set's famous ranges come before its specialist ones; then the rest (not due
 * yet), shuffled. */
function roundOrder(region: Region | null, ids: string[]): string[] {
  if (!region) return shuffle(ids);
  const cards = readStore()?.ranges ?? {};
  const now = today();
  const card = (id: string) => cards[key(region.index.region, id)];
  const fresh = ids.filter((id) => !card(id)).map((id) => region.byId.get(id)!).sort(byFame).map((f) => f.id);
  return [
    ...shuffle(ids.filter((id) => card(id) && card(id).due <= now)),
    ...fresh,
    ...shuffle(ids.filter((id) => card(id) && card(id).due > now)),
  ];
}

/** The names offered for a highlighted range, in random order: it and up to three others, from the
 * ranges the round asks first, then from the rest of its set, then from the sub-ranges of the set's
 * sibling ranges when the set is small. Names are told apart by their text, so a range named as the
 * answer is never offered twice. */
function choicesFor(region: Region | null, setId: string, scope: QuizScope, target: string | undefined): string[] {
  const f = target ? region?.byId.get(target) : undefined;
  if (!region || !f) return [];
  const seen = new Set([displayName(f)]);
  const others: string[] = [];
  const take = (pool: Feature[]) => {
    for (const o of shuffle(pool)) {
      if (others.length >= CHOICES - 1) return;
      if (seen.has(displayName(o))) continue;
      seen.add(displayName(o));
      others.push(o.id);
    }
  };
  take(rangesOf(region, setId, scope));
  take(askable(region, setId));
  const parent = region.byId.get(setId)?.parent;
  const cousins = (parent ? region.byId.get(parent)?.children ?? [] : [])
    .filter((id) => id !== setId)
    .flatMap((id) => askable(region, id));
  take(cousins);
  return shuffle([f.id, ...others]);
}

export interface Answer {
  /** The range asked for, the range clicked or named, and whether they are the same. */
  target: string;
  clicked: string;
  right: boolean;
  /** The range's first answer this round: only that one moves its Leitner box. */
  first: boolean;
}

export interface Quiz {
  setId: string;
  kind: QuizKind;
  scope: QuizScope;
  /** Ranges the round asks (rangesOf). */
  size: number;
  /** The range asked for, or null once the round is over. */
  target: string | null;
  /** "Name the highlighted range": the ranges whose names are offered, the target's among them. */
  choices: string[];
  /** The answer to the current question, until the next one. */
  answer: Answer | null;
  /** Questions answered this round, and ranges missed at least once. */
  asked: number;
  missed: number;
  /** Ranges still to be answered right this round, the current one included. */
  left: number;
  /** Set when the round is over: its result as stored. */
  finished: SetProgress | null;
  /** A range clicked on the map, or a name chosen. */
  click: (id: string) => void;
  next: () => void;
  restart: () => void;
}

interface State {
  /** The region, set, kind and scope the round is for (a new one starts a render after they change). */
  of: string;
  queue: string[];
  choices: string[];
  missed: Set<string>;
  answer: Answer | null;
  asked: number;
}

/** One round over a set; a new round starts when the set, the kind of question or the scope changes. */
export function useQuiz(region: Region | null, setId: string, kind: QuizKind, scope: QuizScope): Quiz {
  const regionId = region?.index.region ?? "";
  const of = `${key(regionId, setId)}/${kind}/${scope}`;
  const idsOf = (r: Region | null) => (r ? rangesOf(r, setId, scope).map((f) => f.id) : []);
  const fresh = (ids: string[]): State => {
    const queue = roundOrder(region, ids);
    return {
      of, queue, choices: kind === "name" ? choicesFor(region, setId, scope, queue[0]) : [], missed: new Set(), answer: null, asked: 0,
    };
  };
  const [ids, setIds] = useState(() => idsOf(region));
  const [state, setState] = useState<State>(() => fresh(ids));
  const [finished, setFinished] = useState<SetProgress | null>(null);

  useEffect(() => {
    const next = idsOf(region);
    setIds(next);
    setState(fresh(next));
    setFinished(null);
  }, [region, setId, kind, scope]); // `of`, idsOf and fresh follow these four

  // Each answer is stored once, here, not in a state update (React may run those twice).
  useEffect(() => {
    const a = state.answer;
    if (a?.first && regionId) recordAnswer(regionId, a.target, a.right);
  }, [state.answer, regionId]);

  // The round is over: stored once, here, as above.
  const over = state.of === of && ids.length > 0 && state.queue.length === 0;
  const firstTry = ids.length - state.missed.size;
  useEffect(() => {
    if (over) setFinished(recordRound(regionId, setId, kind, scope, firstTry, ids.length));
  }, [over, regionId, setId, kind, scope, firstTry, ids.length]);

  const click = useCallback((id: string) => {
    setState((s) => {
      const target = s.queue[0];
      if (!target || s.answer || !region?.byId.has(id)) return s;
      if (kind === "name" && !s.choices.includes(id)) return s; // only an offered name answers
      const right = id === target;
      return {
        ...s,
        answer: { target, clicked: id, right, first: !s.missed.has(target) },
        asked: s.asked + 1,
        missed: right ? s.missed : new Set([...s.missed, target]),
      };
    });
  }, [region, kind]);

  const next = useCallback(() => {
    setState((s) => {
      if (!s.answer) return s;
      const [target, ...rest] = s.queue;
      const queue = s.answer.right
        ? rest
        : [...rest.slice(0, ASK_AGAIN_AFTER), target, ...rest.slice(ASK_AGAIN_AFTER)];
      const choices = kind === "name" ? choicesFor(region, setId, scope, queue[0]) : [];
      return { ...s, queue, choices, answer: null };
    });
  }, [region, setId, kind, scope]);

  const restart = useCallback(() => {
    setState(fresh(ids));
    setFinished(null);
  }, [of, ids]); // fresh follows `of`

  return {
    setId,
    kind,
    scope,
    size: ids.length,
    target: state.queue[0] ?? null,
    choices: state.choices,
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
