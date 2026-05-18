# What’s next — roadmap (May 2026)

You confirmed **P1 multi-task** and **P5 overlay U1–U2** work. This doc lists **remaining P5**, **Safari/browser scope**, **orb visuals**, and later phases.

---

## Done recently

| Item | Status |
|------|--------|
| P1 — comprehension, TaskGraph, parallel tools, reminder due time | ✅ Working |
| P5 U1–U2 — overlay bottom-right, tap orb, captions left | ✅ Shipped |
| P5 U2b — Jarvis breathing core (filaments + pulse) | ✅ Shipped |
| Safari search MVP — `safari_search` open Google + read top titles | ✅ Shipped (best-effort) |

---

## P5 — overlay (remaining)

| Step | What | Why |
|------|------|-----|
| **U3** | Wake word “Omniboard” (Porcupine / openWakeWord) | Summon without shortcut |
| **U4** | Tray icon states: idle / listening / busy | At-a-glance status |
| **U5** | Per-task status in captions (“Opening Safari…”, “Adding reminder…”) | P4 UX on overlay |
| **U6** | Click-outside to dismiss; optional “pin” setting | Feels more native |
| **U7** | Multi-monitor: overlay on active display | Laptop + external screen |

**Jarvis orb polish (ongoing)**

| Step | What |
|------|------|
| **V1** | ✅ Breathing SVG core + filaments (idle/listen/think colors) |
| **V2** | React to mic level (filament speed/brightness from `energy`) |
| **V3** | Optional particle drift on canvas for main-window large orb |
| **V4** | Haptic / sound cue on listen start (subtle) |

---

## Safari & browser actions (your request)

### What you asked for

> “Open Safari and search latest news on Donald Trump” → search in Safari → **show sites/results** in the assistant reply.

### What we ship today (Tier 1–2)

| Tier | Behavior | Tool |
|------|----------|------|
| **1** | Open Safari to Google search URL | `safari_search` |
| **2** | After ~2.5s, read **top result titles** from the page via Safari JavaScript (Google SERP) | same tool, `read_results: true` |
| **Reply** | Lists numbered titles in overlay captions | aggregator `summary` |

**Example phrases**

- “Open Safari and search for latest news on Donald Trump”
- “Search up COVID vaccines in Safari”
- “Open Safari and add a reminder…” (still two tasks: search collapsed or launch + reminder)

**Honesty**

- Results come from **what Safari’s front tab shows**, not a hidden API.
- If Google changes layout or blocks JS, you may get “Results are in Safari (couldn't read titles…)”.
- Grant **Automation → Safari** in System Settings.

### Planned browser scope (Tiers 3–5)

| Tier | Capability | Effort | Notes |
|------|------------|--------|-------|
| **3** | `safari_open_url` — open any URL in Safari | S | “Open this link in Safari” |
| **3** | `safari_read_page` — summarize visible article text | M | AppleScript + JS `document.body.innerText` |
| **4** | New tab, back/forward, find on page | M | AppleScript |
| **4** | **Chrome / Arc** same pattern (URL + read) | M | Per-browser module |
| **5** | Playwright/Puppeteer sidecar for reliable SERP scrape | L | Optional; not “in Safari” but dependable |
| **5** | Live web search API (Brave/Exa) with “also opened in Safari” | M | Fast titles; Safari for reading |

**Comprehension rules (next)**

- “search **in Safari**” vs “search the web” (default Safari on Mac)
- Don’t attach search to wrong app (“in Reminders search …” → clarify)
- Three-way: open Safari + search + reminder → 3 tasks, ordered waves

---

## P2–P4 — brains (still on the list)

| Phase | Deliverable |
|-------|-------------|
| **P2** | 50-phrase golden tests in CI; fuzzy/time hardening |
| **P3** | Specialist executors (`AutomationRoleExecutor` runs tasks, not bus stubs) |
| **P4** | Stream task plan to overlay before execute |

---

## P6 — resident Mac app

- `.dmg` / `electron-builder`
- Launch at login (you have plist example)
- Background API + tray health
- Wake word tied to overlay (U3)

---

## P7 — more macOS apps

From `PHASE3_MACOS_SERVICES_PLAN.md`:

- Mail read, Notes create/search
- Calendar **create** event (with confirm UI)
- Settings UI for allow-list + permissions (no `.env` editing)

---

## Suggested order (next 4 builds)

```text
1. Safari search polish + tests     ← you are here (MVP shipped)
2. P5 U5 — task status in captions
3. P5 V2 — orb reacts to mic energy
4. P5 U3 — wake word “Omniboard”
5. P2 golden tests
6. Tier 3 Safari (open URL, read article)
7. P6 packaging
```

---

## Try Safari search now

Restart API + desktop, then say:

```text
Open Safari and search for latest news on Donald Trump
```

Allow **Automation → Safari** when macOS prompts. You should see Safari open and captions list top result titles when the page loads.

---

## Decisions for you

1. **Google vs DuckDuckGo** default for `safari_search`? (Currently Google.)
2. **Wait time** before reading results (default 2.5s) — increase if titles often missing?
3. **Wake word** before or after more browser tools?
