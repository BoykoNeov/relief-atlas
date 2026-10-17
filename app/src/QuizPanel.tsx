import { useEffect, type ReactNode } from "react";
import { ancestry, displayName, type Feature, type Region } from "./data";
import { askable, dueSets, memoryOf, MIN_SET, progressOf, type Quiz, type QuizKind } from "./quiz";

const count = (v: number) => v.toLocaleString("en-GB");

const KINDS: [QuizKind, string][] = [["click", "Click the range"], ["name", "Name the range"]];

/** A day as "on 18 Oct", or "tomorrow". */
function onDay(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  const date = new Date(y, m - 1, d);
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  if (date.toDateString() === tomorrow.toDateString()) return "tomorrow";
  return `on ${date.toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`;
}

/** How a range clicked by mistake is named: GMBA's filler for the area no named sub-range covers
 * has no name of its own. */
function clickedName(f: Feature | undefined): string {
  if (!f) return "somewhere else";
  if (f.support === "unnamed") return "an area no named sub-range covers";
  return f.name ?? "an unnamed range";
}

/** Right-hand panel in quiz mode: the question, then whether the click was right (icon and text,
 * not colour alone: CLAUDE.md), then the round's result. */
export function QuizPanel({ region, quiz, onKind, onExit }: {
  region: Region; quiz: Quiz; onKind: (kind: QuizKind) => void; onExit: () => void;
}) {
  const set = region.byId.get(quiz.setId);
  const target = quiz.target ? region.byId.get(quiz.target) : undefined;

  // "Name the range": keys 1 to 4 choose a name (Enter then moves on, from the focused button).
  const { kind, choices, answer, click } = quiz;
  useEffect(() => {
    if (kind !== "name" || answer || !choices.length) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return;
      const n = Number(e.key);
      if (n >= 1 && n <= choices.length) {
        e.preventDefault();
        click(choices[n - 1]);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [kind, choices, answer, click]);

  if (!set) return <aside className="panel" />;

  let body: ReactNode;
  if (quiz.size < MIN_SET) {
    body = (
      <p className="quiz-note">
        {displayName(set)} has {quiz.size === 0 ? "no named sub-ranges" : "only one named sub-range"} to ask about.
        Pick a larger set on the left.
      </p>
    );
  } else if (quiz.finished) {
    const firstTry = quiz.size - quiz.missed;
    body = (
      <>
        <p className="quiz-ask">Round complete</p>
        <p className="quiz-result">
          Right first time: <strong>{count(firstTry)} of {count(quiz.size)}</strong>
          {quiz.missed > 0 && <> ({count(quiz.missed)} needed another go)</>}.
        </p>
        <p className="muted">
          Best round for this set: {count(quiz.finished.best)} of {count(quiz.finished.size)} · rounds played: {count(quiz.finished.rounds)}
        </p>
        <NextReview region={region} setId={quiz.setId} />
        <div className="quiz-actions">
          <button className="quiz-button primary" onClick={quiz.restart} autoFocus>Play again</button>
          <button className="quiz-button" onClick={onExit}>Back to exploring</button>
        </div>
      </>
    );
  } else if (target && quiz.kind === "name") {
    body = <NameQuestion region={region} quiz={quiz} target={target} />;
  } else if (target) {
    const a = quiz.answer;
    const name = displayName(target);
    body = (
      <>
        <p className="quiz-kind">Click on the map</p>
        <p className="quiz-ask">{name}</p>
        {!a && <p className="muted">Click inside its outline. Zoom in for small ranges.</p>}
        {a?.right && (
          <p className="quiz-feedback right" role="status">
            <span className="quiz-icon" aria-hidden>✓</span>
            <span>Correct. {name} is outlined in blue.</span>
          </p>
        )}
        {a && !a.right && (
          <p className="quiz-feedback wrong" role="status">
            <span className="quiz-icon" aria-hidden>✗</span>
            <span>
              Not quite. You clicked {clickedName(region.byId.get(a.clicked))}, outlined in orange. {name} is
              outlined in blue, and will come up again.
            </span>
          </p>
        )}
        {a && (
          <div className="quiz-actions">
            <button className="quiz-button primary" onClick={quiz.next} autoFocus>
              {quiz.left === 1 && a.right ? "See the result" : "Next question"}
            </button>
          </div>
        )}
        <p className="quiz-count muted">
          {count(quiz.left - (a?.right ? 1 : 0))} of {count(quiz.size)} still to find · {count(quiz.asked)} answered this round
        </p>
      </>
    );
  }

  return (
    <aside className="panel quiz">
      <SetCrumbs region={region} setId={quiz.setId} />
      <h1>Quiz</h1>
      <p className="kind">Sub-ranges of {displayName(set)}</p>
      <div className="region-switch two quiz-kinds" role="radiogroup" aria-label="Question">
        {KINDS.map(([k, label]) => (
          <button key={k} role="radio" aria-checked={k === quiz.kind} className={k === quiz.kind ? "option on" : "option"}
            onClick={() => k !== quiz.kind && onKind(k)}>
            {label}
          </button>
        ))}
      </div>
      {body}
      <button className="link quiz-exit" onClick={onExit}>End quiz</button>
    </aside>
  );
}

/** "Name the highlighted range" (stage 2): the range is highlighted in blue on the map, and its name is one
 * of up to four, numbered for the keys 1 to 4. Once answered, the right name is marked, and a wrong
 * choice too, with an icon as well as colour (CLAUDE.md). */
function NameQuestion({ region, quiz, target }: { region: Region; quiz: Quiz; target: Feature }) {
  const a = quiz.answer;
  const name = displayName(target);
  const chosen = a && !a.right ? region.byId.get(a.clicked) : undefined;
  const drawn = chosen?.parent === quiz.setId; // a name from a sibling set is not drawn
  return (
    <>
      <p className="quiz-kind">Name the range highlighted in blue</p>
      <ol className="quiz-choices">
        {quiz.choices.map((id, i) => {
          const f = region.byId.get(id);
          const mark = !a ? "" : id === a.target ? "right" : id === a.clicked ? "wrong" : "";
          return (
            <li key={id}>
              <button className={`quiz-choice ${mark}`} disabled={!!a} onClick={() => quiz.click(id)}>
                <kbd>{i + 1}</kbd>
                <span>{f ? displayName(f) : id}</span>
                {mark && (
                  <span className="quiz-icon" aria-label={mark === "right" ? "the answer" : "your choice"}>
                    {mark === "right" ? "✓" : "✗"}
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
      {!a && <p className="muted">Choose its name, or press 1 to {quiz.choices.length}. Zoom out to see where it lies.</p>}
      {a?.right && (
        <p className="quiz-feedback right" role="status">
          <span className="quiz-icon" aria-hidden>✓</span>
          <span>Correct. This is {name}.</span>
        </p>
      )}
      {a && !a.right && (
        <p className="quiz-feedback wrong" role="status">
          <span className="quiz-icon" aria-hidden>✗</span>
          <span>
            Not quite. The range highlighted in blue is {name}, and will come up again.{" "}
            {chosen && (drawn
              ? <>{displayName(chosen)}, your choice, is outlined in orange.</>
              : <>{displayName(chosen)}, your choice, is a range of another set.</>)}
          </span>
        </p>
      )}
      {a && (
        <div className="quiz-actions">
          <button className="quiz-button primary" onClick={quiz.next} autoFocus>
            {quiz.left === 1 && a.right ? "See the result" : "Next question"}
          </button>
        </div>
      )}
      <p className="quiz-count muted">
        {count(quiz.left - (a?.right ? 1 : 0))} of {count(quiz.size)} still to name · {count(quiz.asked)} answered this round
      </p>
    </>
  );
}

/** When the set's ranges come back (spaced repetition, ADR 0017 stage 2). */
function NextReview({ region, setId }: { region: Region; setId: string }) {
  const m = memoryOf(region, setId);
  if (m.due > 0) return <p className="muted">{count(m.due)} of its ranges are due for review today.</p>;
  if (!m.next) return null;
  return (
    <p className="muted">
      Next review: {count(m.next.count)} {m.next.count === 1 ? "range" : "ranges"} {onDay(m.next.day)}.
    </p>
  );
}

function SetCrumbs({ region, setId }: { region: Region; setId: string }) {
  return (
    <nav className="crumbs" aria-label="Set">
      {ancestry(region.byId, setId).map((a, i) => (
        <span key={a.id}>
          {i > 0 && <span className="sep">›</span>}
          <span className={a.id === setId ? "here" : "outside"}>{displayName(a)}</span>
        </span>
      ))}
    </nav>
  );
}

/** How a row names its best round, by the kind of question asked. */
const BEST: Record<QuizKind, string> = { click: "best clicking", name: "best naming" };

/** Sets with ranges due, listed at most in the left column (most due first). */
const DUE_SETS = 8;

/** Left-hand column in quiz mode, in place of the list of features (which would give the answers
 * away): which set is asked, larger and smaller sets to switch to, and each one's best round. */
export function QuizSide({ region, setId, kind, onSet, top }: {
  region: Region; setId: string; kind: QuizKind; onSet: (id: string) => void; top: ReactNode;
}) {
  const set = region.byId.get(setId);
  const parent = set?.parent ? region.byId.get(set.parent) : undefined;
  const smaller = askable(region, setId).filter((f) => askable(region, f.id).length >= MIN_SET);
  // Best rounds are per kind of question (the rows show the kind being asked); ranges due are per
  // range, whichever kind asked them.
  const row = (f: Feature, label: string) => {
    const p = progressOf(region.index.region, f.id, kind);
    const due = memoryOf(region, f.id).due;
    return (
      <li key={f.id}>
        <button className="quiz-set" onClick={() => onSet(f.id)}>
          <span>{label}</span>
          <span className="muted">
            {askable(region, f.id).length} ranges{p && ` · ${BEST[kind]} ${p.best} of ${p.size}`}{due > 0 && ` · ${due} due`}
          </span>
        </button>
      </li>
    );
  };
  const played = (k: QuizKind) => {
    const p = set && progressOf(region.index.region, set.id, k);
    const what = KINDS.find(([kk]) => kk === k)![1];
    return p ? `${what}: best round ${p.best} of ${p.size} · ${p.rounds} played` : `${what}: not played yet`;
  };
  const memory = memoryOf(region, setId);
  const due = dueSets(region).filter((d) => d.id !== setId).map((d) => region.byId.get(d.id)!);
  return (
    <nav className="tree quiz-side" aria-label="Quiz sets">
      {top}
      <h2>This set</h2>
      <p className="quiz-here">
        Sub-ranges of {set ? displayName(set) : ""}
        <span className="muted">{played("click")}</span>
        <span className="muted">{played("name")}</span>
        <span className="muted">
          {memory.due > 0 ? `${memory.due} due for review today, asked first` : "None due for review today"}
          {memory.fresh > 0 && ` · ${memory.fresh} never asked`}
        </span>
      </p>
      {due.length > 0 && (
        <>
          <h2>Due for review</h2>
          <ul>{due.slice(0, DUE_SETS).map((f) => row(f, `Sub-ranges of ${displayName(f)}`))}</ul>
          {due.length > DUE_SETS && <p className="muted quiz-more">and {count(due.length - DUE_SETS)} more sets</p>}
        </>
      )}
      {parent?.in_region && askable(region, parent.id).length >= MIN_SET && (
        <>
          <h2>Larger set</h2>
          <ul>{row(parent, `Sub-ranges of ${displayName(parent)}`)}</ul>
        </>
      )}
      {smaller.length > 0 && (
        <>
          <h2>Smaller sets</h2>
          <ul>{smaller.map((f) => row(f, `Sub-ranges of ${displayName(f)}`))}</ul>
        </>
      )}
    </nav>
  );
}
