# 0017 — Quiz mode, stage 1: "Click the range", one level at a time

- Status: accepted
- Date: 2026-10-16

## Context

Quiz mode is half of what the app is for (CLAUDE.md, product pillar 3): "Click the X" on unlabeled outlines, "Name the highlighted feature", progress per set, spaced repetition, difficulty tiers. Until now the app had Explore mode only. All seven continents are on the map, so there is enough to quiz on. The owner left the choice of the next piece of work to Claude, which picked quiz mode and built the smallest slice that works end to end.

What makes a quiz hard to build on this map is not the question but keeping the answer hidden. In Explore mode the map names every range, plain, river and peak. The left list names the drawn ranges and shows each one's fill colour. Hovering shows a river's, a plain's or a peak's name. A pick flies the map to the feature and outlines it.

## Decision

1. **One question type: "Click the range".** The panel names a range and you click it on the map. Mountain ranges only.
2. **A set is one drill-down level:** the sub-ranges of one range, or of the map's top entry, which are the outlines the map draws at that level. The quiz starts on the level being explored. The left column offers the larger set (the parent's level) and every smaller set (a sub-range with sub-ranges of its own), each with its best round. Leaving the quiz returns to exploring that level.
3. **Only fair questions.** A range is asked only if it is named, lies in the region (`in_region`), and is not GMBA's filler for the area no named sub-range covers (`support: "unnamed"`). A set needs two such ranges. Clicking a filler area counts as a wrong answer, and the panel says what it is.
4. **No answer leaks.** In quiz mode:
   - every name on the map is hidden: range, plain, river and peak names, background regions, the highest point;
   - there are no tooltips;
   - the left list is replaced by the set list;
   - the right panel is replaced by the question;
   - the set's ranges get one even tint, not their own colours;
   - the target is never selected, so the map neither flies to it nor outlines it before the answer.

   The fill colours are the same ones Explore shows, so leaving them on would let one mode teach the other's answers by colour.
5. **Only a drawn range takes the click.** Rivers, names and plains do not. GMBA's groups are many small pieces, so a click within 6 px of one range, and of no other, counts as on it. Where two ranges are that close, only a click inside one counts.
6. **Feedback.** An icon and text in the panel; on the map, blue for the range asked for and orange for the one clicked by mistake (never red and green; CLAUDE.md). The "Next question" button takes the focus, so Enter moves on.
7. **A round** asks each range once, in random order. A missed range comes up again three questions later. The round ends when every range has been clicked right once, and the result is how many were right first time.
8. **Progress is kept in this browser** (`localStorage`, key `relief-atlas.quiz`). For each map and set it keeps the rounds played, the best round and the date of the last one. A best score from a set whose size has changed since (after a pipeline re-run) is not compared. The app is private and single-user, and accounts are out of scope (CLAUDE.md). Cleared site data clears the progress.

Code: `app/src/quiz.ts` (sets, rounds, progress), `app/src/QuizPanel.tsx` (the question and the set list), `app/src/MapView.tsx` (`quiz` prop: hidden names and tooltips, clicks, the tint and the two outlines), `app/src/App.tsx` (the Explore / Quiz switch).

Checked in a headless Chrome on the Africa map (2026-10-16):
- with a question open, no name is rendered;
- a wrong click outlines both ranges, and the missed range came back three questions later;
- a full round stored one round, 5 of 6;
- leaving the quiz brings back the names, the colours and the list;
- entering the quiz again on the same set starts a new round, after a finished round and after leaving mid-question.

## Not done in this stage

- "Name the highlighted feature".
- Quizzes on rivers, plains, plateaus and deserts, and peaks.
- Spaced repetition. A round is only a round; nothing is scheduled for another day.
- Difficulty tiers. Ranges carry no sitelink count or importance score in `mountains.json` (peaks do), so tiers need a pipeline change first. The formula is to live in one function with tests (CLAUDE.md).
- Help for very small ranges beyond the 6 px allowance, such as zooming to the set's smaller pieces.
