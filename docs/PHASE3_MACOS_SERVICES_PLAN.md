# Phase 3.2+ — macOS services & “relational” assistant

Builds on working **launch_app** (Phase 3.1). Goal: Omniboard feels like part of your Mac — calendar, people, notes, mail, maps — with honest permissions and real tool results (never fake “I checked your email”).

---

## Vision: relational, not just transactional

| Layer | What the user feels |
|-------|---------------------|
| **Knows you** | Remembers preferences, people, routines (Omniboard memory + optional contact links) |
| **Sees context** | Frontmost app, time of day, next calendar event (observation + calendar read) |
| **Acts safely** | Every action goes through a tool with allow-lists and clear errors |
| **Stays local-first** | Apple apps + on-device data first; cloud accounts only when you connect them |

---

## How deep we integrate (tiers)

```text
Tier 0 — Open / focus app          open -a, open URL           ✅ Safari done
Tier 1 — Read data                 AppleScript / EventKit      Calendar, Contacts, Mail (read)
Tier 2 — Write with confirm        Tool + user confirm         Create event, send draft
Tier 3 — Proactive / relational    Background + memory         Morning brief, “you usually…”
Tier 4 — Deep cloud                OAuth connectors            Gmail API, Google Calendar
```

---

## macOS built-in services — plan by app

### 1. Apps (Tier 0) — extend allow-list

| App | Example commands | Tool | Effort |
|-----|------------------|------|--------|
| Safari | open, focus | `launch_app` | ✅ |
| Notes | open, new note | `launch_app` + later `notes_create` | S |
| Calendar | open, show today | `launch_app` + `calendar_today` | S |
| Mail | open inbox | `launch_app` + `mail_unread_count` | M |
| Contacts | open, find person | `launch_app` + `contacts_search` | M |
| Maps | directions to X | `maps_open` (URL scheme) | S |
| Reminders | open list, add item | `reminders_add` | M |
| Messages | open thread | `launch_app` only (send = hard) | L |
| FaceTime | call contact | `facetime_url` | S |
| Music / Podcasts | play | `launch_app` | S |

**Env today:** `OMNIBOARD_AUTOMATION_ALLOWED_APPS=Safari,Calculator,Notes,Calendar,Mail,Contacts,Reminders,Maps`

**UI next:** Settings → pick apps (no manual `.env` editing).

---

### 2. Calendar (Tier 1–2) — high priority

**User phrases:** “What’s on my calendar tomorrow?”, “Schedule coffee with Alex at 3pm”, “Am I free Friday?”

| Approach | Pros | Cons |
|----------|------|------|
| **EventKit** (Python `pyobjc`) | Fast, structured events | Requires Calendar permission in signed app |
| **AppleScript → Calendar.app** | No extra deps | Slower, brittle on OS updates |
| **Google/Outlook OAuth** (Track E) | Works for cloud calendars | Not “default macOS” only |

**Planned tools:**

| Tool | Action |
|------|--------|
| `calendar_list_events` | `start`, `end`, `limit` → titles, times, locations |
| `calendar_find_free_slot` | duration + date range |
| `calendar_create_event` | title, start, end, calendar name — **confirm in UI** |

**Relational:** inject “next event in 42 min” into chat; remember “user prefers morning meetings” in memory.

**macOS permission:** Calendar access (TCC prompt when first used).

---

### 3. Contacts (Tier 1) — high priority for “relation”

**User phrases:** “What’s Mom’s email?”, “Call John”, “Who is Sarah Chen?”

| Tool | Action |
|------|--------|
| `contacts_search` | name / phone / email fragment |
| `contacts_get` | full card by id |
| `contacts_open` | open Contacts.app on person |

**Implementation:** AppleScript to Contacts or Contacts framework via small native helper.

**Relational:** link memory snippets to contact ids (“Alex = cofounder” stored in Omniboard memory with `contact:alex-uuid` metadata).

**macOS permission:** Contacts.

---

### 4. Mail (Tier 1–2)

**User phrases:** “Any unread emails?”, “Summarize mail from boss today”, “Draft a reply”

| Phase | Capability |
|-------|------------|
| **3.2a** | `mail_unread_count`, `mail_list_recent` (subject, sender, date) via Mail.app AppleScript |
| **3.2b** | `mail_open_message`, `mail_create_draft` (never auto-send without confirm) |
| **3.4** | Gmail / iCloud IMAP OAuth connector for power users |

**Restriction:** Read-only first; send = draft + explicit “Open Mail to send” button.

**macOS permission:** Automation → Mail (AppleScript).

---

### 5. Notes (Tier 1–2)

**User phrases:** “Note: buy milk”, “Find my note about API design”, “Open my meeting notes”

| Tool | Action |
|------|--------|
| `notes_create` | title + body → new note in default/folder |
| `notes_search` | query string |
| `notes_open` | open note by id |

**Implementation:** AppleScript to Notes.app (folder/name limits vary by macOS version).

**Relational:** Omniboard memory mirrors important note titles/summaries (not full sync).

---

### 6. Reminders (Tier 1–2)

**User phrases:** “Remind me to call dentist tomorrow”, “What’s on my shopping list?”

| Tool | Action |
|------|--------|
| `reminders_list` | list name, completed filter |
| `reminders_add` | title, due date, list |
| `reminders_complete` | by title match — confirm |

**Implementation:** AppleScript → Reminders.

---

### 7. Maps (Tier 1)

**User phrases:** “Directions to Apple Park”, “How long to the airport?”

| Tool | Action |
|------|--------|
| `maps_search` | open Maps to query |
| `maps_directions` | from/to — opens Maps (ETA via Maps UI, not scraped) |

**Implementation:** `open "maps://?q=..."` and `maps://?daddr=` URL schemes — fast, no scraping.

**Honesty:** “I opened Maps with directions” not “it’s 34 minutes” unless we add MapKit later.

---

### 8. Messages / Phone (Tier 0–1, careful)

**User phrases:** “Text Mom I’m late”, “Open chat with Alex”

| Safe now | `launch_app Messages`, `messages_open_chat` (open only) |
| Later | AppleScript send — high abuse risk → **always confirm** + allow-list contacts |

**Apple restriction:** Automation approval; may break on macOS updates.

---

### 9. System & files (partial today)

| Capability | Status |
|------------|--------|
| Frontmost app | ✅ observation |
| Files in workspace | ✅ `/files/*` |
| Open URL | ✅ `automation.open_url` |
| Clipboard, screenshots | Planned Tier 2 |
| Shortcuts app | Run named shortcuts via `shortcuts run` — powerful escape hatch |

---

## “Relational” features (cross-cutting)

These are what make it feel like it *knows* you — not single-app tools.

| Feature | Description | Depends on |
|---------|-------------|------------|
| **User profile** | Name, timezone, work hours, tone | SQLite settings |
| **People graph** | Link contacts ↔ memory facts | Contacts + Chroma metadata |
| **Daily brief** | Calendar + reminders + unread mail count | Calendar + Mail tools |
| **Routine learning** | “Every Monday you open Slack first” | Observation + workflows (existing backend) |
| **Proactive nudge** | Menu bar: “Meeting in 10 min” | Calendar + tray (Track A) |
| **Thread memory** | Conversation + voice share same memory | ✅ already |

---

## Suggested build phases

### Phase 3.2 — macOS read toolkit (4–6 weeks of focused work)

1. `maps_open` / `maps_directions` (URL — quick win)  
2. `calendar_list_events` + “what’s tomorrow?”  
3. `contacts_search` + `contacts_get`  
4. `reminders_add` / `reminders_list`  
5. `notes_create` / `notes_search`  
6. Settings UI: allowed apps + permission status  
7. All tools: fast path where possible (no Ollama for simple reads)

### Phase 3.3 — write actions + confirm UX

1. `calendar_create_event` with confirmation modal  
2. `mail_create_draft` (no auto-send)  
3. `reminders_add` with due date parsing (chrono)  

### Phase 3.4 — cloud accounts (optional)

1. Google Calendar + Gmail OAuth  
2. iCloud CalDAV / IMAP (advanced)  
3. `connector_execute` in chat  

### Phase 3.5 — relational layer

1. People graph in memory  
2. Morning brief (tray notification)  
3. Context line in every chat: next event + frontmost app  

### Track A (parallel) — resident Mac citizen

Packaged app, menu bar states, wake word “Omniboard”, launch at login.

---

## Permissions checklist (macOS)

User must grant these once in **System Settings → Privacy & Security**:

| Permission | Used for |
|------------|----------|
| Microphone | Voice orb |
| Accessibility | Global shortcut (optional) |
| Automation | Mail, Notes, Calendar AppleScript |
| Calendar | EventKit |
| Contacts | Contact search |
| Full Disk Access | Only if indexing user folders (optional, later) |

Omniboard Settings should show ✅ / ❌ per permission with “Open System Settings” links.

---

## Example workflows (end state)

| # | You say | Omniboard does |
|---|---------|----------------|
| W1 | Open Safari | ✅ `launch_app` |
| W2 | What’s on my calendar tomorrow? | `calendar_list_events` → natural summary |
| W3 | Remind me to call dentist at 5pm | `reminders_add` |
| W4 | Note: API uses SQLite for settings | `notes_create` |
| W5 | Email from Sarah today? | `mail_list_recent` filtered |
| W6 | Directions to CDG airport | `maps_directions` |
| W7 | Who is Alex in my contacts? | `contacts_search` + memory |
| W8 | Good morning | Brief: next event, reminders, unread count |

---

## What we should NOT promise on macOS alone

- Reading iMessage content at scale without Automation hacks  
- Sending email without you reviewing in Mail  
- Full Files access outside workspace without explicit grant  
- Google Calendar without OAuth setup  

Always: **tool result → honest reply**, same rule as Safari.

---

## Next coding step (when you approve)

**Phase 3.2 sprint 1** (recommended order):

1. `maps_directions` + `open_url` tool  
2. `calendar_list_events` (AppleScript MVP)  
3. `contacts_search`  
4. Diagnostics + Settings: show which tools are live  

Say **“start 3.2 sprint 1”** to begin implementation.
