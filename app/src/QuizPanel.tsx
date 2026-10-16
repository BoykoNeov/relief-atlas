import type { ReactNode } from "react";
import { ancestry, displayName, type Feature, type Region } from "./data";
import { askable, MIN_SET, progressOf, type Quiz } from "./quiz";

const count = (v: number) => v.toLocaleString("en-GB");

/** How a range clicked by mistake is named: GMBA's filler for the area no named sub-range covers
 * has no name of its own. */
function clickedName(f: Feature | undefined): string {
  if (!f) return "somewhere else";
  if (f.support === "unnamed") return "an area no named sub-range covers";
  return f.name ?? "an unnamed range";
}

/** Right-hand panel in quiz mode: the question, then whether the click was right (icon and text,
 * not colour alone: CLAUDE.md), then the round's result. */
export function QuizPanel({ region, quiz, onExit }: { region: Region; quiz: Quiz; onExit: () => void }) {
  const set = region.byId.get(quiz.setId);
  const target = quiz.target ? region.byId.get(quiz.target) : undefined;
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
        <div className="quiz-actions">
          <button className="quiz-button primary" onClick={quiz.restart} autoFocus>Play again</button>
          <button className="quiz-button" onClick={onExit}>Back to exploring</button>
        </div>
      </>
    );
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
      {body}
      <button className="link quiz-exit" onClick={onExit}>End quiz</button>
    </aside>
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

/** Left-hand column in quiz mode, in place of the list of features (which would give the answers
 * away): which set is asked, larger and smaller sets to switch to, and each one's best round. */
export function QuizSide({ region, setId, onSet, top }: {
  region: Region; setId: string; onSet: (id: string) => void; top: ReactNode;
}) {
  const set = region.byId.get(setId);
  const parent = set?.parent ? region.byId.get(set.parent) : undefined;
  const smaller = askable(region, setId).filter((f) => askable(region, f.id).length >= MIN_SET);
  const row = (f: Feature, label: string) => {
    const p = progressOf(region.index.region, f.id);
    return (
      <li key={f.id}>
        <button className="quiz-set" onClick={() => onSet(f.id)}>
          <span>{label}</span>
          <span className="muted">
            {askable(region, f.id).length} ranges{p && ` · best ${p.best} of ${p.size}`}
          </span>
        </button>
      </li>
    );
  };
  const mine = set && progressOf(region.index.region, set.id);
  return (
    <nav className="tree quiz-side" aria-label="Quiz sets">
      {top}
      <h2>This set</h2>
      <p className="quiz-here">
        Sub-ranges of {set ? displayName(set) : ""}
        <span className="muted">{mine ? `Best round ${mine.best} of ${mine.size} · ${mine.rounds} played` : "Not played yet"}</span>
      </p>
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
