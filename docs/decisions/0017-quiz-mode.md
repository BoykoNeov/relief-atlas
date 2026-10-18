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

## Stage 2: "Name the highlighted range", and spaced repetition (2026-10-17)

### Decision

1. **A second kind of question: "Name the highlighted range".** The map highlights one range of the set in blue (a fill and a thick line on a light edge); the panel offers four names, numbered for the keys 1 to 4 (Enter then moves on, from the focused button). The other names come from the same set first, then from the sub-ranges of the set's sibling ranges when the set has fewer than four; a name is never offered twice. A switch in the quiz panel picks the kind of question; the choice is kept in this browser (`relief-atlas.quiz-kind`) and a new round starts on a switch.
2. **The same no-leak rules as stage 1.** No name on the map, no tooltips, the even tint; a map click answers nothing while a range is to be named. Once answered, the right name is marked ✓ and a wrong one ✗ (icon and text, blue and orange). The range of a wrong name is outlined in orange where it is drawn; a name from a sibling set is told apart in text only.
3. **The range is brought into view, whatever the zoom switch says**, since it cannot be named unseen; the view is left alone when the range's extent is in view and its mapped area is that of a square at least 24 px across (an island group's extent can be large while its islands are specks). It is then framed with room round it, its extent a third of the view across, but never farther out than the set's view: a range within the set's view whose room would fill it is shown in the set's view; one outside it (Oceania's Hawaii, which the opening view leaves out, Antarctica's sub-Antarctic islands) is centred. When a round of naming ends or the kind of question changes, the set is framed again.
4. **Spaced repetition: Leitner boxes.** Each range has a box from 1 to 5, due again 1, 2, 4, 8 or 16 days later. A range's first answer in a round counts (a missed range asked again later in the round does not): right moves it up one box when it was due or never asked (a new range answered right goes to box 2, due in 2 days), and leaves it as it is before its day; wrong puts it in box 1, due the next day. Both kinds of question feed the same memory. Days are counted in local time.
5. **Due ranges first.** Every round asks the set's due ranges first, then the others, each part shuffled. The left column shows for the set how many ranges are due today and how many were never asked, a due count on each listed set, and a "Due for review" list of up to eight sets on the map with ranges due, most first. A finished round says when the set's next ranges are due.
6. **Progress format, version 2** (`relief-atlas.quiz`): `{ version: 2, sets: { "<map>/<set id>": { click?, name? } }, ranges: { "<map>/<range id>": { box, due } } }`, keyed by internal IDs (stable, ADR 0004). Best rounds are per set and per kind of question. A stage-1 value (no version) is read as "Click the range" progress and written in the new format on the next answer; a value that cannot be read, or of a later version, is never written over (nothing is stored then).
7. **Ranges cut at the 180th meridian** are outlined in the quiz as in Explore (ADR 0016, app fixes): their outlines are stroked from lines without the meridian edges, and the quiz fills are not antialiased.

Code: `app/src/quiz.ts` (choices, Leitner boxes, the store and its migration), `app/src/QuizPanel.tsx` (the kind switch, the names, due counts), `app/src/MapView.tsx` (`quiz.ask`: the highlight, framing, clicks ignored), `app/src/App.tsx`.

### Checked

In a headless Chrome at 1600×950, on the Africa and Europe maps (2026-10-17):
- with a question of either kind open, every symbol layer but the peak triangles (icons, no text) is hidden, and no tooltip is shown (MapLibre's query of drawn features returns nothing at globe zooms, so the check is that every name layer is hidden, with screenshots);
- a round of each kind completed, with one wrong answer each (the wrong range outlined in orange, the range asked again later);
- a stage-1 value seeded before loading showed its best round, became a version-2 value after the first answer, and both kinds' progress and the ranges' boxes survived a reload;
- ranges seeded as due were asked first, in both kinds; the due counts and the "Due for review" list showed; a version-3 value was left as it was;
- framing spot-checked on Antarctica (the sub-Antarctic islands), Asia (Wrangel Island, across the 180th meridian) and Oceania (Polynesia).

### Not done in stage 2

- Quizzes on rivers, plains, plateaus and deserts, and peaks.
- Difficulty tiers in the app: ranges carry `importance` and `tier` since the pipeline part of stage 2 (below), but the quiz does not use them yet.
- Help for very small ranges in "Click the range" beyond the 6 px allowance.
- A wrong name's orange outline may lie outside the view; the panel does not say so.
- Where the map crosses the 180th meridian or circles the pole (Asia, Oceania, Antarctica), the check whether the range is in view may fail and the map is framed again on every question.


## Stage 2 (pipeline): difficulty tiers for ranges (2026-10-17)

Each range in `mountains.json` now carries `sitelinks`, `wikipedias`, `importance` and `tier` (`pipeline/features/range_tiers.py`; `null` where they do not apply). The app does not use them yet.

- **Counts.** A Wikidata snapshot per map (`wikidata_ranges_<region>`, `wikidata_ranges` for the Atlas; `fetch_ranges`) holds the sitelinks and the Wikipedias with an article of every item GMBA links the map's ranges and their ancestors to, and on the Antarctica map the items of Natural Earth's range polygons. The GMBA step finds the snapshot by the manifest entry's `region`. Items that are now redirects are read through them (82 on the Asia map, 47 on Oceania's, 1 to 16 elsewhere). One item the query service does not have (Q65962313, Southern San Juan Mountains) counts as none.
- **What counts.** Wikipedias with an article, not counting Cebuano (bot-made, as `min_wikipedias`; ADR 0009, stage 4). GMBA's field holds two items for Haramoshi Range; the better-known counts.
- **Score.** A range counts as max(W, A) Wikipedias, where W is its item's count and A is its mapped area as one Wikipedia per 5,000 km², halved for each hierarchy level below 4, and never above 29. So ranges with no item (GMBA's groupings) or almost no articles still rank by size and depth, and area alone never makes tier 1. `importance` = log2(1 + max(W, A)), with the mapped area as a tie-break.
- **Tiers.** Tier 1 from 30 counted Wikipedias, tier 2 from 10, else tier 3. One set of cut-offs on every map (a school atlas is one standard). Tier 1 includes the Atlas, Drakensberg, Ethiopian Highlands, Himalaya, Urals, Caucasus, Tian Shan, Alps, Pyrenees, Apennines, Andes, Rockies, Appalachians, Sierra Nevada and Transantarctic Mountains. Tier 1 counts: Atlas 8, Africa 60, Asia 192, Europe 198, South America 30, North America 87, Oceania 78, Antarctica 7.
- **Which ranges.** Only ranges the quiz can ask (stage 1, point 3) get an importance and a tier. Where one item is linked from a range and a deeper sub-range on the same map (Guadarrama and Sierra de Guadarrama, Sierras de Ventania and Sierra de la Ventana, The Hokonuis and Hokonui Hills, Lubovnianska Vrchovina and its western part), the sub-range ranks by area and depth alone; ranges at one depth keep it (Taskyl Range twice, Cordillera del Mahuidanche and de Oncol). On such a sub-range `wikipedias` still shows the item's count, which is not the reason for its tier.
- **Within a set.** Tiers are on one scale for every map, so many sets are all tier 3 (North America 312 of 425); the app can rank a set's ranges by `importance`.

Owner's decisions (2026-10-18), on the questions held at first: tier 1 starts at 30 counted Wikipedias, as built (at 40 the Sierra Madres, Brooks Range, Coast Mountains and the High, Middle and Anti-Atlas would be tier 2); one scale for every map, the app ranking a set's ranges by `importance` when it needs levels within a set; ranges GMBA links to an item of another kind (Dominica and Saint Lucia to their countries, Meghalaya to the state, islands such as Corsica and Crete) keep that item's count, since their names are familiar.

Tests: `tests/test_range_tiers.py`.

## Stage 3: best-known ranges first, and two framing fixes (2026-10-18)

The owner chose how difficulty works in the quiz (2026-10-18), out of four options: a switch between the best-known ranges and all of them, with new ranges asked better known first. The others were three fixed levels (often empty: many sets are all tier 3), the order alone, and wrong names in "Name the range" as well known as the right one.

### Decision

1. **"Best-known only" or "All ranges".** A second switch in the quiz panel, kept in this browser (`relief-atlas.quiz-scope`, "All ranges" at first, as before); a switch starts a new round. "Best-known only" asks a set's ranges of tier 1 or 2 (stage 2, pipeline). Where fewer than two are, it asks the better-known half of the set, at least two, by `importance` and then mapped area; as tiers are cut from the same count as `importance`, that half holds any tier-1 or tier-2 range. A set of two asks both. One function decides it (`rangesOf` in `app/src/quiz.ts`), and everything that counts a set's ranges goes through it: the round, its size, the due and never-asked counts, the "Due for review" list (a set is listed only for due ranges its rounds would ask) and the row counts ("4 of 8 ranges"). The panel says which ("Sub-ranges of Montes de Toledo · the 4 best-known of 8"). So that ranges learnt under "All ranges" do not go unreviewed while "Best-known only" is on, the left column then also says how many less-known ranges are due on the map, with a button that switches to "All ranges" (a point raised in review the same day).
2. **New ranges better known first.** A round asks the ranges due for review first, shuffled; then the ranges never asked, by `importance` (then mapped area); then the rest, not due yet, shuffled. So a new set's famous ranges come before its specialist ones, in either scope.
3. **Names offered** in "Name the range" come from the ranges the round asks first, then from the rest of the set, then from the sibling sets as before.
4. **Progress per scope.** A set's best round is reset when the set's size changes (stage 1), and the two scopes' sizes differ, so each scope keeps its own: "All ranges" under the kind of question as before (`click`, `name`), "Best-known only" under `click-known` and `name-known`. The store stays version 2: the new keys are added beside the old ones, and stage-2 progress reads as "All ranges" progress. A range's Leitner box is one, whichever scope asked it.
5. **Is a range in view: fixed past the 180th meridian and round the pole.** The quiz frames a range to name unless it is seen already (stage 2, point 3). On the maps that cross the 180th meridian a range's extent runs in longitudes beyond 180° (Hawaii's 200° to 205°), while the view's centre is within ±180°; on the flat map (zoomed in) its box was projected a world away and never counted as seen, so the map was framed again on every question. Measured before the fix on Asia and Oceania: every range past the meridian (Wrangel Island, Chukotka's ranges, Hawaii, the Marquesas, Samoa) counted as not seen when centred at zoom 6; after it, all but the ones too small to see at that zoom count as seen. The box is now taken on the copy of the world nearest the view's centre. On the Antarctica map a range's box of longitudes and latitudes round the pole is meaningless (the Transantarctic Mountains' runs from -180° to 180°); its cap is used instead, by points round its edge, as the map frames by caps (ADR 0016). This is a precaution to match the framing, not a failure reproduced: at the set's view the old check happened to count the Transantarctic Mountains as seen, and missed it only zoomed in, where it is too large to be seen whole anyway. A point more than 85° from the view's centre counts as not seen (on the globe MapLibre projects the far side too).
6. **A wrong answer shows both ranges.** After a wrong answer, the range asked for (blue) or the one clicked or named by mistake (orange) could lie outside the view: zoomed in by hand in "Click the range", or a name chosen whose range is far off. Where either is not seen, the two are framed together (their joint extent, or their joint cap round the pole).

Code: `app/src/quiz.ts` (`rangesOf`, the round's order, progress per scope), `app/src/QuizPanel.tsx` (the switch, counts), `app/src/MapView.tsx` (`inView`, `showBoth`), `app/src/data.ts` (`capPoints`; ranges' `wikipedias`, `importance` and `tier`), `app/src/App.tsx`.

### Checked

In a headless Chrome at 1600×950 (2026-10-18):
- the fixed `inView` on six maps (all but South America): of 404 ranges framed as the quiz frames them, from 14 sets per map and the sets with ranges past the meridian, 393 count as seen afterwards; the 11 that do not (Polynesia and Micronesia, each in two sets, two North American groups spanning 70° of longitude, the Mount Lofty Ranges, the Crozet Islands, the Asande Highland, the Ouaddaï Highlands and Submeseta Norte: island groups, very wide groups and small or thin ranges) are framed at the set's view or with room round them, and asking them again frames the same view;
- rounds of "Name the range" (12 questions, choice 1 each time) with map moves counted per question: Chukotka Mountains (Asia) moved before 6 questions of 12, Hawaii (Oceania) before 8, the Transantarctic Mountains before 6, not before every one (presumably where the range was not in view; not checked question by question); the Carpathians (Europe) before none, the East African Highlands (Africa) before 2 (the old code was not measured on these two sets). Moves after a wrong answer (both ranges framed, point 6) are counted apart;
- Montes de Toledo (Europe, one range of tier 2 among 8): "Best-known only" asked the 4 better-known, Monfragüe first; a stored "All ranges" best of 7 of 8 was kept beside the new best of 4 of 4; then "All ranges" asked the 4 never asked first, in order of `importance`, and showed the best of 7 of 8;
- two specialist ranges due today in Montes de Toledo are counted, and the set listed for review, under "All ranges" only; under "Best-known only" the left column says "2 less-known ranges are due on this map", and its button switched to "All ranges";
- a wrong answer with the asked range off-screen (zoomed in on another): both in view afterwards, on the Carpathians, Hawaii, Chukotka and the Transantarctic Mountains.

### Not done in stage 3

- Quizzes on rivers, plains, plateaus and deserts, and peaks.
- Help for very small ranges in "Click the range" beyond the 6 px allowance.
