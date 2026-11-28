# Reusable prompt: build the ConceptDNA presentation

Copy everything between the lines into Claude, ChatGPT, Gemini, v0, Lovable,
Bolt or any coding agent. It carries the full brief plus the real facts, so the
model has no reason to invent anything.

Two notes before you paste:

- **If the tool has access to your repo** (Claude Code, Cursor, Windsurf), keep
  the "Audit first" section. The model should read the code before writing.
- **If it does not** (ChatGPT web, v0, Lovable, Gemini), delete the "Audit
  first" section. The Facts block below is then the only source of truth, and
  you should add the line: *"Use only the facts in this prompt. Do not invent
  features, file names, numbers or architecture."*

---

## THE PROMPT

I need an interactive presentation website that explains a project I built. I
will present it in a 5 minute company selection round: about 1 minute demoing
the live product, then about 3.5 minutes on this website explaining how it
works.

### The project

ConceptDNA is an adaptive NEET preparation platform. NEET is the Indian medical
entrance exam. It has two sides:

- **Admin side**: uploads NEET question paper PDFs, an automated pipeline
  extracts and verifies every question, admin approves them into a question
  bank.
- **Student side**: students sit tests, the platform builds a per topic profile
  of what they know, and every later test is selected from that profile.

### Why I built it (this is the opening of the talk)

1. NEET is moving to computer based testing over the coming years. Students who
   have only practised on paper will sit it on a screen.
2. Very few platforms exist for this. There are video libraries and PDF dumps,
   but almost nothing that runs the test, marks it, and says what to do next.
3. The real problem: a student finishes a mock, sees "480 out of 720", and that
   is where it ends. One static number. No topic breakdown, and no way to know
   whether they are improving or getting worse.

### Audit first (delete this section if the tool cannot read my code)

Before writing anything, read the codebase and confirm every claim below
against the real code. If something in my Facts block contradicts the code,
tell me which, and use the code. Do not write a single line of the presentation
until you have reported what you found and I have approved it.

### Facts to use (all verified, do not change these)

**Scale**
- 20+ students currently testing on it
- 6,000+ verified questions in the bank
- 100+ papers ingested per batch
- Monorepo: Next.js front end, FastAPI back end, PostgreSQL on Supabase

**Architecture**
- Browser talks only to Next.js. Fetching happens server side, so no token or
  key reaches the client.
- Next.js calls FastAPI with the student's signed Supabase token. FastAPI
  verifies that token itself, then loads the profile from Postgres. Role and
  access come from the database, never from the token.
- Supabase handles auth and stores page images.
- A Celery worker on a Redis queue calls Gemini and writes new questions in.
- Student side only reads. Admin side is the only writer, and it runs outside
  the request cycle so a slow model call never blocks a student sitting a test.

**Application flow (eight screens)**
Landing `/` -> Demo test `/demo` -> Demo result `/demo/result` -> Enrol
`/onboarding` -> Dashboard `/student` -> Sit a test `/student/tests/[id]` ->
Report `/student/tests/[id]/result` -> Progress `/student/progress`

Key points: the demo test needs no signup at all. Access is decided server
side. Answers autosave as they are picked. The countdown is checked against the
server clock, so closing the laptop does not buy extra time.

**Admin ingestion pipeline (eight stages)**
1. **Upload** - 100+ papers at once, each a question PDF paired with a
   solutions PDF. Every file runs its own pipeline so one bad paper never
   stalls the batch.
2. **Queue** - Celery and Redis. Jobs acknowledge late, so a worker dying
   halfway through causes a redo rather than a loss.
3. **Read text** - the PDF's own text layer is read first, before any vision
   call is spent.
4. **Parse** - three parsers run separately: questions, answer key, worked
   solutions. None can see what the others found.
5. **Join** - the three pieces join on the question number printed on the
   paper, so stem, correct option and explanation line up by evidence rather
   than a model's guess.
6. **Recover** - only pages that came out broken get re rendered at 300 DPI and
   sent to Gemini, which keeps cost small.
7. **Classify** - subject, chapter, topic, difficulty, estimated time.
8. **Verify** - ten checks, then an independent pass that re solves the
   question without seeing the answer key, then admin approval.

**The extracted record (one per question)**
From the question PDF: question number, stem, four options with one flagged
correct, source page.
From the solutions PDF: the correct option from the key, and the worked
explanation kept word for word and never rewritten by a model.
Added by classification: subject, chapter, topic, difficulty, estimated time,
confidence score. Anything under 0.70 confidence is held for review, not
published.

**Adaptive selection**
- Evidence gates: 3 answers on a topic before that topic's score is trusted,
  20 answers in a subject before adaptive selection switches on. In practice
  about 5 tests in.
- Before that point (baseline split): 40% broad coverage, 30% new ground,
  30% light targeting.
- After it (adaptive split): **50% weak topics, 20% recent mistakes, 20% new
  ground, 10% maintenance of strong topics**.
- Recomputed from the student's own history every time a test is generated.

**Milestone papers**
- 180 questions, 45 per subject, +4 / -1 marking, 720 max marks. The exact
  shape of a real NEET sitting, deliberately not personalised so it stays
  comparable.
- They unlock in order, next opens when the previous is cleared.
- The score becomes an All India Rank, placing the student against every NEET
  candidate nationally. Shown as a band that tightens as more full length
  papers are sat, never as a single number.

### What NOT to include

- No source code snippets and no database schema. The story is the flow, not
  the implementation.
- Nothing about the payment gateway integration.
- Do not invent a peer leaderboard. The rank is a national estimate shown as a
  range, not a ranking against other users of the platform.
- Do not invent any feature, file, number or integration not listed above.

### Structure (8 sections)

1. **Title** - project name, one line description, my name, and the four scale
   numbers.
2. **Problem** - the three points under "Why I built it", ending on a before /
   after contrast: "480 / 720, one number, no context" versus "per topic, over
   time".
3. **Architecture** - an animated system diagram. Nodes appear one per key
   press and the connections draw themselves in.
4. **Application flow** - the eight screens as a track. Each step highlights
   one screen and shows its route and what happens there.
5. **Ingestion pipeline** - the eight stages as a track, same interaction, one
   stage lighting up per key press with its explanation.
6. **The extracted record** - the two source PDFs on one side, the assembled
   record on the other, fields flying in from whichever PDF they came from.
7. **Adaptive selection** - the evidence gates, then two stacked bars: the
   baseline split, then the adaptive split.
8. **Milestone and close** - the 180 / 45 / +4-1 / 720 facts, the rank band,
   then a closing slide.

### Interaction

- I control everything. Nothing auto advances.
- Right arrow and Space go forward, Left arrow goes back. Within a section each
  press reveals the next thing before moving on to the next section.
- A progress indicator showing where I am, clickable to jump to any section.
- "P" toggles a presenter overlay with speaker notes for the current section
  and a 3.5 minute countdown. Hidden by default.
- "F" toggles fullscreen.

### Design

- Modern, polished and professional. Dark theme.
- **No neon or heavily saturated colours.** Use a deep slate or navy base with
  desaturated accents. Think Linear, Vercel or Stripe, not a gaming UI.
- A subtle living background: slow drifting gradient washes over a fine grid.
  Slow enough to read as depth, never as motion that competes with the content.
- Animations must be purposeful. Every one should explain something.
- Minimal text on screen. I do the talking. Prefer diagrams and short labels
  over paragraphs.
- Must read well on a 1920x1080 screen share and on a laptop. Fonts large
  enough to read over a video call.

### Writing style (important)

- **Never use em dashes.** Use full stops, commas or restructure the sentence.
- Write like a person explaining their own work, not like marketing copy.
  Avoid "not just X, but Y", avoid three item rhetorical lists, avoid starting
  sentences with "Think of it as".
- Short, plain, direct sentences.

### Technical

- Vite + React + TypeScript + Framer Motion.
- **Must work fully offline.** No fonts, scripts or images loaded from a CDN at
  runtime. Bundle fonts from npm.
- Put all content (section copy, speaker notes, diagram nodes, chart data) in
  **one data file** so I can edit the wording without touching components.
- Build it in a folder called `/presentation` so it does not touch my existing
  project code.
- Give me the commands to install, run and build.

### Speaker notes

Write short speaker notes for each section in simple spoken English. Each
section should take 20 to 40 seconds to say and the total must fit in 3.5
minutes. Put them in the presenter overlay and also save them to
`SPEAKER_NOTES.md`.

### Before you tell me it is done

Run it, click through every step, and fix anything broken. Confirm the step
counts match the content, that nothing crashes at the last step of a section,
and that the total speaker note budget fits inside 3.5 minutes.

---

## Alternative ways to present the same thing

The website is one option. Depending on the room, these may serve you better.

| Option | Best when | Effort |
|---|---|---|
| **Interactive deck** (what you have) | Live screen share, you are driving, technical audience | Built |
| **Leave behind one pager** | They want something to review after, or pass to a colleague | Low |
| **Narrated screen recording** | Async round, or you cannot rely on their network | Medium |
| **Live demo with a prepared script** | Non technical panel who want to see it work | Low |
| **Written case study** | Portfolio, GitHub README, LinkedIn, future applications | Medium |

### 1. Leave behind one pager

A single page PDF: the problem in three lines, the architecture diagram, the
pipeline as eight boxes, the adaptive split bar, and the four scale numbers.
They keep it after you leave the room. Ask for it with:

> Take the content file from my presentation and produce a single page A4 PDF
> summary. Problem at the top in three lines, architecture diagram, the eight
> stage pipeline, the adaptive split chart, and the scale numbers. Same
> professional dark or light palette. No code.

### 2. Narrated screen recording

Record yourself walking the deck with the speaker notes, 3.5 minutes, and send
the link. Useful when the round is asynchronous, or as insurance in case their
video call drops your screen share. Loom or OBS both work.

### 3. The two minute version

Have a cut down path ready in case they say "you have two minutes". On the
current deck that is: Title, Problem, then jump the progress rail straight to
Ingestion, then Adaptive, then close. You can click the rail to skip, so this
needs no rebuild.

### 4. Written case study

The strongest thing for a portfolio, because it outlives the interview. Same
narrative, written out, with the diagrams as images. Put it in the repo README
so anyone who opens your GitHub sees it.

### 5. Questions to have answers ready for

Whatever format you choose, this deck invites these. Prepare them:

- How long does a 100 paper batch take end to end?
- What is your extraction accuracy, and how do you measure it?
- What happens when the model gets an answer wrong and the admin does not catch
  it?
- Why Celery rather than running it inline or using serverless functions?
- How do you stop a student from seeing the same question twice?
- What does it cost per paper in model calls?
