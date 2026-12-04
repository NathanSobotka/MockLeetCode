# Prompt: restyle the MockLeetCode frontend as "Bento glass" (pixel-exact)

Copy everything below the line into a new Claude Code session opened in `C:\MockLeetCode`.

---

Restyle the MockLeetCode Vue frontend (`frontend/`) so that it looks **exactly** like the six approved mockups. This is a pixel-level port, not a loose interpretation. Keep all existing behaviour, data fetching, routes, composables and tests. Follow CLAUDE.md, including writing in-depth notes on each design choice as you go.

## Source of truth

The approved mockups are checked in as HTML at `docs/design/bento/`:

| Mockup file | Vue target |
|---|---|
| `AppDashboard.dc.html` | `src/views/DashboardView.vue` |
| `AppProblems.dc.html` | `src/views/ProblemListView.vue` |
| `AppWorkspace.dc.html` | `src/views/WorkspaceView.vue` (+ its panels) |
| `AppResult.dc.html` | the submission-result state of the workspace (ResultsPanel / a result view) |
| `AppRoadmap.dc.html` | **new** `src/views/RoadmapView.vue` at route `/roadmap` |
| `AppProgress.dc.html` | `src/views/ProgressView.vue` |

**Read each mockup file in full before you build its screen.** Every colour, size, spacing, radius, font size, letter-spacing, border and shadow in those files is final. Copy the values literally; do not round them, swap in "close enough" Tailwind-ish values, or invent new ones. If this prompt and a mockup file ever disagree, the mockup file wins.

How to read the mockup syntax (it is a small templating format, not Vue):
- Everything inside `<x-dc>` is the markup. `<helmet>` holds the fonts and the shared CSS classes (`.gd .gt .gl .gi .d .m .mu .lm`).
- `{{name}}` is a value hole, and `<sc-for list="{{rows}}" as="p">` repeats its children once per item; this maps to `v-for="p in rows"`. `onClick="{{f.pick}}"` maps to `@click`.
- The `<script type="text/x-dc">` at the bottom has a `renderVals()` function. It returns the sample data and the **computed styles**: colours per difficulty and status, bar heights, which item is highlighted. Port those rules exactly into computed properties, fed by real API data instead of the sample data.
- `<a href="AppX.dc.html">` links map to router links: Dashboard `/`, Problems `/problems`, Workspace `/problems/:slug`, Roadmap `/roadmap`, Progress `/progress`, and Result is the workspace's result state.
- Each mockup is drawn at **1440×960**. At that viewport size, your page must overlay the mockup with no visible difference.

## 1. Design tokens (`src/style.css`)

Replace the current palette. Keep the old variable names as aliases pointing at the new values (`--bg`, `--panel`, `--panel-2`, `--border`, `--text`, `--muted`, `--accent`, `--easy`, `--medium`, `--hard`, `--pass`, `--fail`, `--warn`), so every existing component picks up the new look.

```css
:root {
  --ink-bg: #0A0A0B;               /* page background */
  --burgundy: #6D001A;
  --cream: #F1E6CF;                /* ACCENT ONLY: text, active nav pill, primary buttons, bars, ring */
  --cream-muted: rgba(241,230,207,0.7);
  --cream-faint: rgba(241,230,207,0.5);
  --copper: #C8784E;               /* secondary accent: Medium/Hard, failures, overdue, in-progress */
  --on-cream: #0A0A0B;             /* text on cream buttons/pills */
  --row: rgba(255,255,255,0.06);   /* pill list rows */
  --track: rgba(241,230,207,0.12); /* progress/ring track */
  --radius-card: 30px;
  --radius-pill: 999px;
}
```

Alias mapping:
- `--easy` → cream-muted
- `--medium` → cream
- `--hard` → copper
- `--pass` → cream
- `--fail` → copper
- `--warn` → copper
- `--accent` → cream

Fonts, loaded once in `index.html`:
`https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap`

Global rules:
- `body { margin:0; background:#0A0A0B; color:#F1E6CF; font-family: Inter, system-ui, sans-serif; }`
- `a { color:#F1E6CF; text-decoration:none }`
- Remove the old underline-on-hover rule.

Shared classes, copied verbatim from the mockup `<helmet>`:
```css
.gd,.gt,.gl,.gi{backdrop-filter:blur(30px) saturate(150%);-webkit-backdrop-filter:blur(30px) saturate(150%);border-radius:30px;box-shadow:inset 0 1px 0 rgba(255,255,255,0.14),0 30px 70px rgba(0,0,0,0.45)}
.gd{background:rgba(15,15,15,0.55);border:1px solid rgba(241,230,207,0.12)}        /* dark glass  */
.gt{background:rgba(109,0,26,0.5);border:1px solid rgba(200,120,78,0.28)}          /* burgundy tint */
.gl{background:rgba(42,10,18,0.62);border:1px solid rgba(241,230,207,0.38);color:#F1E6CF} /* cream-outline */
.gi{background:rgba(241,230,207,0.08);border:1px solid rgba(241,230,207,0.16)}     /* inner */
.d{font-family:'Bebas Neue',Impact,sans-serif;font-weight:400;line-height:0.88}    /* display */
.m{font-family:'JetBrains Mono',monospace;font-size:11px;letter-spacing:0.05em}    /* spec label */
.mu{color:rgba(241,230,207,0.7)}
.lm{color:rgba(241,230,207,0.7)}
```
Wrap these in a `GlassCard.vue` component (`tone: 'dark'|'tint'|'outline'|'inner'`, `as` prop for `section`/`a`/`router-link`), but the rendered CSS must stay identical.

Page shell, used by every view:
- Root: `position:relative; min-height:960px; overflow:hidden; background:#0A0A0B`. The Workspace uses `height:100vh` instead; see below.
- The glow layer is an absolutely positioned `inset:0; pointer-events:none` div with `aria-hidden`. Each screen has its **own** gradient positions, so copy the one from that screen's mockup. Dashboard example:
  `radial-gradient(640px 520px at 25% 30%, rgba(109,0,26,0.95), transparent 70%), radial-gradient(560px 460px at 80% 45%, rgba(109,0,26,0.65), transparent 70%), radial-gradient(520px 320px at 70% 100%, rgba(241,230,207,0.12), transparent 70%)`
- Grid: `position:relative; display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:18px; padding:24px`. Dashboard and Progress use `grid-auto-rows:minmax(200px,auto)`; Result uses `minmax(180px,auto)`. Wherever there's a header bar, add `grid-template-rows:auto` so the header row doesn't stretch.

Shared component specs:
- **Header bar** (`AppHeader.vue`, every page except the Dashboard): `.gd`, `grid-column:1/-1`, `padding:14px 18px 14px 28px`, flex with wrap, `align-items:center; gap:12px`.
  - Logo: a router link to `/` reading "MOCKLEETCODE", `.d` at 30px.
  - Nav: `margin-left:auto; padding:4px; gap:4px; border-radius:999px; background:rgba(255,255,255,0.07)`, text `12px/600`, `letter-spacing:0.1em`, uppercase. Items are Home / Problems / Roadmap / Progress.
  - Each item: `padding:12px 14px; border-radius:999px`. Inactive: `.mu`. Active: `background:#F1E6CF; color:#0A0A0B`, plus `aria-current="page"`.
  - The Workspace and Result screens use a different header (round back button + problem title); see below.
- **Primary button:** `height:52px; padding:0 28px; border-radius:999px; background:#F1E6CF; color:#0A0A0B; font-weight:700; font-size:13px; letter-spacing:0.1em; text-transform:uppercase`.
  - Small variant: `height:44px; padding:0 22px; font-size:12px`.
  - Secondary variant: same shape with `background:rgba(255,255,255,0.08)` (or `rgba(0,0,0,0.3)` on tint cards) and cream text.
- **Pill row:** `display:flex; gap:14px; align-items:center; padding:12px 18px; border-radius:999px; background:rgba(255,255,255,0.06)`. The problem list uses `min-height:48px; padding:0 18px`.
- **Progress bar:** an outer `height:8px` (10px on the Progress difficulty and Roadmap detail bars), `border-radius:999px; background:rgba(241,230,207,0.12)`, with an inner `height:100%; border-radius:999px; background:#F1E6CF; width:<pct>%`. On the Roadmap detail card the track is `rgba(241,230,207,0.16)`.
- **Acceptance ring:** a 150×150 SVG with two circles at `cx=75 cy=75 r=62 fill=none stroke-width=12`.
  - Track circle: stroke `rgba(241,230,207,0.12)`.
  - Value circle: stroke `#F1E6CF`, `stroke-linecap=round`, `transform=rotate(-90 75 75)`, `stroke-dasharray="<pct*3.896> 390"` (68% → 265).
  - Centre label: `.d` at 52px. Caption below it: `.m .lm`.
- **Spec label:** `<p class="m mu" style="margin:0">` in UPPERCASE ("SOLVED", "UP NEXT", "MINUTES · 5.2H").

## 2. Screens

The bullets below give the structure and the exact sizes. The mockup file has every remaining inline style, so copy those too.

### Dashboard: `AppDashboard.dc.html`
4-column grid. There is no header bar: the nav lives inside the hero card.

1. **Hero:** `.gd`, `grid-column:span 2; grid-row:span 2; padding:30px 34px`, flex column, `justify-content:space-between; gap:24px`.
   - Top row: the "MOCKLEETCODE" logo (`.d` 30px) and the pill nav (as in the header bar, with Home active).
   - Bottom block, in order:
     - spec label "WED 03.12 · SESSION 27" (`margin:0 0 12px`), built from the real date and session count;
     - h1 `.d` at 124px, `margin:0 0 20px`, reading "TONIGHT:<br>STACKS." (the focus concept, uppercased, with a trailing full stop);
     - a paragraph (`.mu`, 15px, line-height 1.6, `max-width:380px`, `margin:0 0 20px`);
     - the primary button "Continue", linking to the current problem.
2. **Solved:** `.gt` link to `/progress`, `padding:24px`, flex column with space-between.
   - Label "SOLVED".
   - `.d` 104px value "14", followed by a span at 44px, opacity 0.7, reading "/30".
   - Footer `.m .mu` reading "7 EASY · 6 MED · 1 HARD".
3. **Acceptance:** `.gl`, `padding:24px`, centred column with `gap:8px`. Holds the ring and the caption "ACCEPTANCE".
4. **Streak:** `.gi`. Label "STREAK"; `.d` 104px "06" (zero-padded) with a 36px span reading " DAYS" at opacity 0.7; footer "BEST 09".
5. **Minutes:** `.gt`. Label "MINUTES · 5.2H".
   - Bar row: `display:flex; align-items:flex-end; gap:8px; height:110px`, with 7 bars at `flex:1; border-radius:999px`.
   - Bar height = `round(minutes / max * 110)px`.
   - Colour: `rgba(241,230,207,0.32)`, except the highlighted day (today or the max), which is `#F1E6CF`.
6. **Up next:** `.gd`, `grid-column:span 2; padding:24px 26px`, column with `gap:8px`.
   - Head row: label "UP NEXT" and a link "ALL PROBLEMS →" (`.m`, `padding:8px 0`).
   - Three pill rows, each a link to the workspace: number (`.m .mu`), title (`flex:1`, 14px/500), difficulty (`.m`, `color:#C8784E`).
7. **Review:** `.gl`, `grid-column:span 2; padding:24px 26px`.
   - Head row: h2 `.d` 40px "REVIEW" and a small primary button "Start review".
   - Rows: pill rows with title (14px/600) and a status (`.m`). Status colour is `#C8784E` for OVERDUE and `rgba(241,230,207,0.7)` otherwise.

### Problems: `AppProblems.dc.html`
Grid with no auto-rows, starting with the header bar.

1. **Title card:** `.gt`, `grid-column:span 3; padding:28px 30px`, flex with wrap, `align-items:flex-end; justify-content:space-between; gap:20px`.
   - Spec label "30 PROBLEMS · 14 SOLVED" (`margin:0 0 10px`).
   - h1 `.d` 96px "PROBLEMS.".
   - Filter group: `role="group"`, `aria-label="Filter by difficulty"`, `padding:4px; gap:6px; border-radius:999px; background:rgba(0,0,0,0.25)`.
   - Filter buttons: ALL / EASY / MEDIUM / HARD, each a `<button aria-pressed>` with `height:44px; padding:0 18px; border:0; border-radius:999px; font:600 12px Inter; letter-spacing:0.1em`. Active: cream background with `#0A0A0B` text. Inactive: transparent with `rgba(241,230,207,0.75)` text.
   - Wire the filters to `useProblemFilters`.
2. **Resume:** `.gl` link, `padding:24px`, column with space-between and `gap:16px`. Label "PICK UP WHERE YOU LEFT OFF"; `.d` 40px "0015 NEXT TALLER BUILDING"; a small primary pill "RESUME" with `align-self:flex-start`.
3. **List:** `.gd`, `grid-column:span 3; padding:22px 24px`, column with `gap:8px`.
   - Head row (`padding:0 18px 6px`): "# · TITLE" on the left, "{n} SHOWN" on the right.
   - Rows are pill rows with `min-height:48px`, each column a fixed width:
     - number: `.m .mu`, `width:36px`;
     - title: `flex:1`, 14px/500;
     - concept: `.m .mu`, `width:130px`, uppercase;
     - difficulty: `.m`, `width:64px`. Colour: HARD `#C8784E`, MEDIUM `#F1E6CF`, EASY `rgba(241,230,207,0.7)`;
     - status: `.m`, `width:70px`, right-aligned. SOLVED `#F1E6CF`, TRIED `#C8784E`, otherwise "—" in `rgba(241,230,207,0.5)`.
4. **By concept:** `.gl`, `padding:24px`, column with `gap:14px`. h2 `.d` 36px "BY CONCEPT". Each item has a name row (13px/600, with `.m` "a/b" on the right, `margin-bottom:6px`) above an 8px progress bar.

### Workspace: `AppWorkspace.dc.html`
- Root: `height:100vh` (960 in the mockup), `overflow:hidden`. Its glow is at 20%/30% and 85%/60%; copy it from the file.
- Grid: `height:100%; box-sizing:border-box; grid-template-columns:minmax(0,1fr) minmax(0,2fr) minmax(0,1fr); grid-template-rows:auto minmax(0,1fr) minmax(0,1fr); gap:18px; padding:24px`.

1. **Header:** `.gd`, `grid-column:1/-1; padding:12px 14px 12px 18px`, flex with `gap:12px`. In order:
   - a round back link: `44×44`, `border-radius:999px`, `background:rgba(255,255,255,0.08)`, "←";
   - the number (`.m .mu`);
   - the title (`.d` 30px, uppercase);
   - a difficulty tag (`.m`, `padding:6px 12px`, `border-radius:999px`, `background:rgba(200,120,78,0.15); color:#C8784E`);
   - the timer (`.m .mu`, `margin-left:auto`, "⏱ 18:42"), driven by `useWorkSession`;
   - a Run pill (secondary, 44px);
   - a Submit pill (primary, 44px, `padding:0 24px`).
2. **Description:** `.gd`, `grid-row:span 2; padding:24px; overflow:auto`, column with `gap:16px`.
   - Concept tags: `.m` pills with `padding:6px 12px`, `background:rgba(255,255,255,0.08)`.
   - The statement in 14px with line-height 1.65, rendered through `MarkdownView`.
   - An example box: `.gi`, `border-radius:20px; padding:16px`, label "EXAMPLE", then 12px mono text with line-height 1.8.
   - A "CONSTRAINTS" block.
3. **Editor:** `.gd`, `grid-row:span 2; padding:0; overflow:hidden`, flex column.
   - Tab bar: `padding:14px 20px; border-bottom:1px solid rgba(241,230,207,0.1)`.
     - Filename pill: `.m`, `padding:6px 12px`, `background:rgba(241,230,207,0.12)`.
     - Right-aligned label `.m .mu` "PYTHON 3.12 · AUTOSAVED".
   - Monaco fills the rest, with `padding-top:18px`. Use a custom theme (`monaco.editor.defineTheme`):
     - background transparent / `#00000000` (if Monaco won't accept a transparent background, use `#141012`);
     - foreground `#F1E6CF`;
     - keywords `#C8784E`;
     - function and class names `#F1E6CF` at weight 500;
     - comments `rgba(241,230,207,0.45)`, i.e. `#F1E6CF73`;
     - numbers `#E8C48A`;
     - line numbers `rgba(241,230,207,0.45)`;
     - selection `rgba(109,0,26,0.6)`.

     Editor font: JetBrains Mono, 14px, line-height 1.75 (`lineHeight: 24.5`). No minimap, no line highlight border.
4. **Tests:** `.gl`, `padding:22px`, column with `gap:10px; overflow:auto`.
   - Head: h2 `.d` 32px "TESTS" and `.m .lm` "LAST RUN 2/3".
   - Rows are pill rows with `padding:10px 16px; gap:10px`: a 10px status dot, the input (`.m` 12px, cream, `flex:1`), and the result (`.m`). PASS is `#F1E6CF`; FAIL is `#C8784E`, for both the dot and the text.
5. **Ask Claude:** `.gt`, `padding:22px`, column with `gap:12px`.
   - Head: h2 `.d` 32px "ASK CLAUDE" and `.m .mu` "HINTS 1/3".
   - Blurb: 13px `.mu`.
   - Suggestion pills: `.m`, `padding:8px 12px`, `background:rgba(0,0,0,0.25)`.
   - Input, pinned to the bottom with `margin-top:auto`: `height:46px; padding:0 6px 0 18px; border-radius:999px; background:rgba(0,0,0,0.3)`, with a 36px round cream send button showing "↑" in `#0A0A0B`.
   - Host the existing `HelpPanel` / `ChatPanel` / `AiPanel` inside this card and restyle them to match.

### Submission result: `AppResult.dc.html`
Glow: the first radial is `700px 560px at 22% 35%, rgba(109,0,26,1)`. Grid: `grid-template-rows:auto; grid-auto-rows:minmax(180px,auto)`. The header is the workspace header, but on the right it shows `.m .mu` "SUBMISSION #4 · 21:07" instead of the buttons.

1. **Verdict:** `.gt`, `grid-column:span 2; grid-row:span 2; padding:32px 34px`, column with space-between and `gap:24px`.
   - Label "VERDICT".
   - h1 `.d` 132px, two lines: "WRONG<br>ANSWER." (or ACCEPTED. / TIME LIMIT. etc.).
   - Summary: 15px `.mu`, `max-width:420px`.
   - Buttons: primary "FIX CODE" and secondary "ASK CLAUDE WHY" (52px, `background:rgba(0,0,0,0.3)`).
2. **Tests passed:** `.gl`, `padding:24px`.
   - Label "TESTS PASSED"; `.d` 96px "12" followed by a 40px span at opacity 0.6 reading "/14".
   - A row of one dot per test: `display:flex; gap:4px`, each `flex:1; height:8px; border-radius:999px`. Failed is `#C8784E`; passed is `rgba(241,230,207,0.75)`.
3. **Runtime:** `.gi`. Label "RUNTIME"; `.d` 96px "41" with a 40px "MS" at opacity 0.7; footer "O(N) · ONE PASS".
4. **Failing case:** `.gd`, `grid-column:span 2; padding:24px 26px`.
   - Label "FAILING CASE · HIDDEN TEST 9".
   - A 3-column grid with `gap:10px`:
     - Input and Expected: `.gi` boxes with `border-radius:20px; padding:16px`, a `.m .mu` label, and the value in `.m` at 16px.
     - "YOUR OUTPUT": `background:rgba(200,120,78,0.14); border:1px solid rgba(200,120,78,0.4)`, with the label and value in `#C8784E`.
5. **Hint:** `.gl`, `grid-column:span 2; padding:24px 26px`.
   - h2 `.d` 36px "HINT".
   - Body: 14px with line-height 1.65.
   - Code-line badge: `.m`, `padding:10px 16px`, `border-radius:999px`, `background:rgba(200,120,78,0.15); color:#C8784E`.
6. **Past submissions:** `.gd`, `grid-column:span 2`. Pill rows hold "#n" (`.m .mu`, `width:26px`), the verdict text (14px/600; Accepted in cream, everything else copper) and the time (`.m .mu`).

### Roadmap: `AppRoadmap.dc.html` (new route `/roadmap`, add it to `router/index.ts`)
Data comes from the backend concept graph (`content/concepts.yaml`, via the learning router). Tiers are Foundation, Core and Advanced, in roadmap order.

1. Header bar, with Roadmap active.
2. **Three tier cards:** Foundation is `.gd`, Core is `.gt`, Advanced is `.gl`. Each has `padding:24px`, column with `gap:8px`.
   - Head row (`margin-bottom:8px`, baseline-aligned): h2 `.d` 40px tier name, and `.m .mu` "solved/total".
   - Each concept is a `<button class="pill" aria-pressed>`:
     - Base styles: `display:flex; align-items:center; gap:10px; width:100%; min-height:46px; padding:0 18px; border:0; border-radius:999px; font:500 14px Inter; text-align:left`.
     - Contents: a 10px dot, the name (`flex:1`), and `.m` "a/b" at opacity 0.75.
     - Unselected: `background:rgba(255,255,255,0.07); color:#F1E6CF`. Selected: `background:#F1E6CF; color:#0A0A0B`, with the dot set to `currentColor`.
     - Dot: mastered (a == b) is `#F1E6CF`; in progress is `#C8784E`; not started is hollow, `border:1.5px solid rgba(241,230,207,0.6)`.
3. **Detail card:** `.gt`, `padding:28px`, column with `gap:16px`.
   - Spec label "{TIER} · SELECTED".
   - h1 `.d` 64px with the concept name, uppercase.
   - SOLVED row with "a / b", above a 10px bar on a `rgba(241,230,207,0.16)` track.
   - "STATUS · MASTERED/IN PROGRESS/NOT STARTED".
   - A primary "PRACTICE" button with `margin-top:auto`, linking to `/problems` filtered by the concept.
4. **Legend:** `.gd`, `grid-column:1/-1; padding:20px 26px`, flex with `gap:22px`. "KEY", then the three dot samples with labels, then a right-aligned "PREREQUISITES UNLOCK LEFT → RIGHT".

### Progress: `AppProgress.dc.html`
Grid: `grid-template-rows:auto; grid-auto-rows:minmax(200px,auto)`, starting with the header bar (Progress active).

1. **Solved:** `.gt`, as on the Dashboard, with the footer "47% OF THE SET".
2. **Acceptance:** `.gl` ring, captioned "ACCEPTANCE · 41 SUBMISSIONS".
3. **Heatmap:** `.gd`, `grid-column:span 2; padding:24px`.
   - Head: "LAST 12 WEEKS" on the left, "STREAK 06 · BEST 09" on the right.
   - Grid: `grid-template-columns:repeat(12,minmax(0,1fr)); grid-template-rows:repeat(7,14px); grid-auto-flow:column; gap:5px`, with cells at `border-radius:4px`.
   - Four levels: `rgba(241,230,207,0.08)`, `rgba(200,120,78,0.35)`, `#C8784E`, `#F1E6CF`.
   - Legend aligned right: "LESS", four 12px swatches with `border-radius:3px`, "MORE".
   - Restyle `components/charts/ActivityHeatmap.vue`; don't replace it.
4. **By difficulty:** `.gi`, `padding:24px; gap:16px`. Three 10px bars: Easy fill is cream; Medium and Hard fills are copper. Name is 13px/600; count is `.m .mu`.
5. **By concept:** `.gl`, `grid-column:span 2; padding:24px 26px`.
   - Head: h2 `.d` 40px "BY CONCEPT" and a link "ROADMAP →" (`.m`, `#C8784E`).
   - Body: a 2-column grid with `gap:12px 24px` of 8px bars.
6. **Recent submissions:** `.gd`, `padding:24px`. Pill rows with `padding:10px 16px; gap:10px`: an 8px dot, the title (13px/500, ellipsis), and the verdict code (`.m`). AC is cream; WA / TLE / RE are copper.

Restyle `BarChart`, `MeterRow`, `StatTile` and `viz.css` to these exact specs.

## 3. Responsive (not in the mockups, so add it)
- At 1440×960 and up, match the mockups exactly.
- **≤1100px:** grids become `repeat(2,minmax(0,1fr))`. Spans of 3 become `span 2`. The Workspace becomes a scrolling 2-column layout: editor full width, description and the side cards below.
- **≤700px:** one column. Reset every `grid-column`/`grid-row` span to `auto` and set the Workspace back to `height:auto`. Display sizes use `clamp()`: the 124/132px h1s become `clamp(64px,14vw,132px)`, and the 96–104px stats become `clamp(64px,18vw,104px)`. Nothing may scroll sideways at 390px wide.

## 4. Accessibility
- Text must pass WCAG AA on each glass tone; check `.mu` text on `.gt` especially.
- Every interactive target is at least 44px tall.
- Filter and concept pills use `aria-pressed`; nav links use `aria-current="page"`; glow layers are `aria-hidden`; the ring SVG has `role="img"` and an `aria-label`.
- Fallback: in `@supports not (backdrop-filter: blur(1px))` and `@media (prefers-reduced-transparency: reduce)`, raise each glass background's alpha to 0.92.

## 5. How to work and verify
1. Start with tokens, fonts, `GlassCard`, `AppHeader`, the buttons and the Monaco theme. Then build the Dashboard and **stop so I can review it** before doing the rest.
2. For each screen, read its mockup file first, then build it. Afterwards, screenshot your page at 1440×960 (`npm run dev`) and go through the mockup file element by element: every card, its span, padding, tone, font size and colour. List any differences and fix them before moving on. (The mockup files won't render on their own, because they need the design canvas's runtime. If I attach screenshots of the canvas, compare against those too.)
3. At the end, run `npm test` and `npm run build` (vue-tsc); both must pass. Check every page at 1440, 1024 and 390px wide.
