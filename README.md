# Relief Atlas

An app for learning **physical geography**: mountain ranges and their sub-ranges, rivers and their tributaries, plateaus, plains and deserts, on a natural-colour relief map. Click a feature to see its facts, or switch to Quiz mode to practise mountain ranges ("Click the range", "Name the highlighted range") with spaced repetition.

It covers seven continents: Africa, Asia, Europe, South America, North America, Oceania and Antarctica. It runs in a desktop web browser only (no phone or tablet layout).

## Read this first: you build the map yourself

This repository holds the **program**, not the **map data**. The data comes from public sources (Natural Earth, GMBA, Wikidata, GeoNames, HydroSHEDS and others) and is far too big for the repository. Their licences also do not allow us to hand out the finished map, so there is no ready-made download and no website to open.

So the first start has two parts: a one-time **build** (a download of about 5.6 GB, then processing that takes **hours** for all seven continents, and less for one) and then the app itself, which starts in seconds. After the build you do not repeat it.

The build uses about **8 GB of disk space** (downloads, working files and the finished map, which is about 0.6 GB). Keep at least 12 GB free.

## Step 1: install three free programs

Developed and tested on **Windows 11**. The commands below should also work on macOS and Linux, but that is untested; the double-click start file is Windows only.

| Program | What it is for | Get it |
|---|---|---|
| **Git** (optional) | downloading the code | https://git-scm.com/downloads, or skip it and use "Download ZIP" in step 2 |
| **Node.js** (the LTS version) | runs the app | https://nodejs.org/ |
| **uv** | installs Python and the build tools for you | https://docs.astral.sh/uv/getting-started/installation/ |

On Windows 11 you can install all three by pasting this into PowerShell:

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
```

Close and reopen PowerShell afterwards so it finds the new programs.

## Step 2: get the code

With Git:

```powershell
git clone https://github.com/BoykoNeov/relief-atlas.git
cd relief-atlas
```

Without Git: on the repository page press the green **Code** button, then **Download ZIP**, unpack it, and open PowerShell in the unpacked folder.

## Step 3: build the map

Start with **Africa**, because the app opens on it:

```powershell
uv sync
uv run python -m pipeline.build_all africa
```

- `uv sync` installs Python 3.12 and the libraries (a few minutes, once).
- `build_all` downloads every data source first (about 5.6 GB, even when you build one continent), then builds Africa. It prints each step and how long it took.
- You can **stop it and run the same command again**: finished steps and finished downloads are skipped, and if a step fails it says which one.
- To see what is done and what is left: `uv run python -m pipeline.build_all --list`.

Good to know:

- You need an internet connection for the whole build, including the last step (the relief basemap reads Natural Earth's large colour rasters over the network instead of downloading them).
- **The build has so far only been run on the owner's machine, with the owner's earlier downloads.** GeoNames and Wikidata change every day, and a fresh download will differ from the data the hand-made fix lists in `pipeline/features/` were checked against. Some steps deliberately stop when they meet data those lists do not cover (for example a pair of peaks that matches only in part), so a first build may stop with an error message. If it does, please [open an issue](https://github.com/BoykoNeov/relief-atlas/issues) and paste the message.

Add the other continents when you want them, one at a time or all at once:

```powershell
uv run python -m pipeline.build_all asia
uv run python -m pipeline.build_all            # all seven continents
```

A continent you have not built shows an error in the app ("run the pipeline for this region first"); the other continents still work.

## Step 4: start the app

**Windows:** double-click **`Start Relief Atlas.bat`**. The first time it installs the app's libraries, then opens http://localhost:5178/ in your browser. Keep its window open while you use the app; close it to stop the app.

**Any system:** in a terminal in the repository folder:

```
npm install --prefix app
npm run dev --prefix app
```

then open http://localhost:5178/.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Node.js is not installed" | Install Node.js (step 1), then close and reopen the terminal. |
| `uv` is not recognised | Install uv (step 1), then close and reopen the terminal. |
| The start file says the map has not been built | Do step 3. |
| The app shows an error for a continent | Build it: `uv run python -m pipeline.build_all <continent>` (`africa`, `asia`, `europe`, `south_america`, `north_america`, `oceania`, `antarctica`). |
| The build stops with `FAILED` | Read the message above it. A network failure usually goes away if you run the same command again. |
| "Only N GB free" | Free disk space; the build wants at least 12 GB free. |
| "Port 5178 is in use" | The app is probably already running in another window; open http://localhost:5178/. |

## Using the app

- **Explore:** pick a continent at the top of the left panel, click a range, river, plateau, plain or desert on the map or in the list, and read its facts, its parts and its breadcrumb. Click a part to go one level deeper.
- **Quiz:** switch to Quiz at the top of the left panel. Choose "Click the range" or "Name the highlighted range", then which ranges to ask about (all of one range's sub-ranges, or only the best known). Your progress is kept in your browser.

## For developers

- Project notes and conventions: [`CLAUDE.md`](CLAUDE.md). Design decisions: [`docs/decisions/`](docs/decisions/). Naming policy for disputed names: [`docs/naming.md`](docs/naming.md).
- Pipeline: Python 3.12 in [`pipeline/`](pipeline/); `build_all.py` runs the steps in order, and each step can be run alone (see `CLAUDE.md`). App: React, Vite, TypeScript and MapLibre GL in [`app/`](app/).
- Version: every commit raises it by 0.001 (1.000, 1.001, …, 1.999, 2.000). It is worked out from the number of commits in git by [`app/version.ts`](app/version.ts), not stored in a file, so there is nothing to bump by hand. The app shows it under the Explore / Quiz switch, with "+changes" when there are uncommitted edits; restart the app to see a new one.
- Tests (after a build): `uv run pytest` runs everything and takes about 15 minutes; `uv run pytest --changed` runs only what your change can affect.

## Data sources and licences

The **code** is under the [MIT licence](LICENSE). The **data** it downloads keeps its own licences, listed with the required credits in [`docs/licensing.md`](docs/licensing.md):

- Natural Earth (public domain): coastlines, rivers, land, regions and the relief colours.
- GMBA Mountain Inventory v2 (CC BY 4.0): mountain outlines. Snethlage et al. (2022), *Scientific Data* 9, 149, https://doi.org/10.1038/s41597-022-01256-y
- Wikidata (CC0) and GeoNames (CC BY 4.0): names, facts and peaks.
- HydroSHEDS v1 / HydroRIVERS (World Wildlife Fund): rivers that Natural Earth lacks. Its licence does not allow passing the data on, which is why you build the map from the original download and why built maps must not be published or put on a website.
- EB Garamond, the font the map's names are drawn with (SIL Open Font Licence 1.1).
- Copernicus DEM is read only to check where peaks are drawn; nothing from it is built into the map.

The look of the map is inspired by Raven Maps' wall map of Africa. None of their data is used.
