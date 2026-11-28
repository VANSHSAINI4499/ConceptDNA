/**
 * ============================================================================
 *  THE ONLY FILE YOU NEED TO EDIT.
 * ============================================================================
 *  Every word of on-screen copy, every speaker note, every diagram node and
 *  every image path lives here.
 *
 *  Each section declares `steps`: how many key presses it takes to walk
 *  through it. Step 0 is what you see on arrival. If you add a card or a
 *  stage, bump `steps` to match and run `npm run check`.
 *
 *  House style: no em dashes in on-screen copy or notes. The check script
 *  fails the build if one creeps in.
 * ============================================================================
 */

export const PRESENTER = {
  name: "Vansh",
  /**
   * TODO: put your university here. Left blank on purpose rather than filled
   * with a guess. While it is blank the hero simply omits the line.
   */
  university: "",
  project: "ConceptDNA",
  tagline:
    "NEET is moving online, and almost nothing exists to prepare students for it. ConceptDNA turns every attempt into a profile of what a student actually knows.",
  talkSeconds: 300,
};

/* ========================================================================== */
/*  IMAGERY                                                                   */
/* ========================================================================== */
/**
 * Paths are relative to public/ and carry no leading "./" on purpose: the
 * deploy base is applied by asset() in components/Media.tsx, because the deck
 * is served from the site root locally but from /presentation on the web.
 *
 * Drop real files at these paths and they appear automatically. Until then
 * each slot renders a designed fallback, never a broken image.
 *
 *   photographs  ->  presentation/public/photos/
 *   app captures ->  presentation/public/shots/
 *
 * See public/photos/README.md and public/shots/README.md.
 */
export const media = {
  /**
   * The hero image is a capture of the live site, not a photograph, so the
   * frame has to carry its own ratio. heroRatio must match the file: at
   * 1902x915 that is 2.079. Re-measure and update it if the capture changes,
   * or the frame and the image stop agreeing and bars or cropping return.
   */
  heroPhoto: "photos/hero-study.png",
  heroRatio: 1902 / 915,
  closingPhoto: "photos/ff.png",
  shots: {
    studentDashboard: "shots/student-dashboard.jpg",
    testPlayer: "shots/test-player.png",
    adminUpload: "shots/admin-upload.png",
    adminReview: "shots/admin-review.jpg",
  },
};

/* ========================================================================== */
/*  1. HERO                                                                   */
/* ========================================================================== */

export const titleStats = [
  { value: "20+", label: "students testing" },
  { value: "6,000+", label: "verified questions" },
  { value: "100+", label: "papers per batch" },
  { value: "180 Q", label: "NEET format milestones" },
];

/* ========================================================================== */
/*  2. PROBLEM                                                                */
/* ========================================================================== */

export const problemBeats = [
  {
    icon: "monitor" as const,
    tag: "The shift",
    title: "NEET is going online",
    body: "The exam is moving to computer based testing over the coming years. Students who have only ever practised on paper will sit it on a screen.",
  },
  {
    icon: "search" as const,
    tag: "The gap",
    title: "Almost nothing is built for it",
    body: "There are plenty of video libraries and PDF dumps. Very few platforms actually run the test, mark it, and tell a student what to do next.",
  },
  {
    icon: "gauge" as const,
    tag: "The real problem",
    title: "A score is a dead number",
    body: "A student finishes a mock, sees 480 out of 720, and that is where it ends. No topic breakdown, no sense of whether they are getting better or worse.",
  },
];

/** The before / after band under the three columns. */
export const problemContrast = {
  before: {
    label: "What a student gets today",
    value: "480",
    unit: "/ 720",
    note: "One number. No context, no direction.",
  },
  after: {
    label: "What ConceptDNA gives back",
    note: "Accuracy, pace and direction, per topic.",
    topics: [
      { name: "Laws of Motion", pct: 42, state: "weak" as const },
      { name: "Thermodynamics", pct: 61, state: "mid" as const },
      { name: "Cell Structure", pct: 88, state: "strong" as const },
    ],
  },
};

/* ========================================================================== */
/*  3. PRODUCT                                                                */
/* ========================================================================== */

export interface ProductPanel {
  id: string;
  audience: "Student" | "Admin";
  title: string;
  body: string;
  shot: string;
  /** Shown in the mock browser chrome, and used by the fallback wireframe. */
  route: string;
  wire: "dashboard" | "test" | "upload" | "review";
  step: number;
}

export const productPanels: ProductPanel[] = [
  {
    id: "student",
    audience: "Student",
    title: "Sit a test, get a profile back",
    body: "Answers save as they are picked and the countdown is checked against the server clock. The report that follows breaks the attempt down by subject, topic and time spent.",
    shot: media.shots.testPlayer,
    route: "/student/tests/[id]",
    wire: "test",
    step: 1,
  },
  {
    id: "admin",
    audience: "Admin",
    title: "Turn paper PDFs into a question bank",
    body: "An admin uploads papers in bulk, watches each one move through extraction, then reviews and approves what came out. Nothing reaches a student before that approval.",
    shot: media.shots.adminUpload,
    route: "/admin/question-papers",
    wire: "upload",
    step: 2,
  },
];

/* ========================================================================== */
/*  4. ARCHITECTURE                                                           */
/* ========================================================================== */

export type ArchLayer = "client" | "api" | "process" | "ai" | "data";

export const archLayers: { id: ArchLayer; label: string }[] = [
  { id: "client", label: "Client" },
  { id: "api", label: "Backend" },
  { id: "process", label: "Processing" },
  { id: "ai", label: "AI" },
  { id: "data", label: "Data" },
];

export interface DiagramNode {
  id: string;
  label: string;
  sub: string;
  x: number;
  y: number;
  w: number;
  h: number;
  layer: ArchLayer;
  step: number;
}

export interface DiagramEdge {
  id: string;
  path: string;
  label: string;
  lx: number;
  ly: number;
  step: number;
  dashed?: boolean;
  /** Seconds for one pass of the travelling dot. */
  dur?: number;
}

export const ARCH_VIEWBOX = "0 0 1140 548";

export const archNodes: DiagramNode[] = [
  { id: "browser", label: "Browser", sub: "student / admin", x: 36, y: 250, w: 174, h: 80, layer: "client", step: 0 },
  { id: "web", label: "Next.js", sub: "Vercel", x: 284, y: 234, w: 186, h: 80, layer: "client", step: 0 },
  { id: "api", label: "FastAPI", sub: "Render", x: 538, y: 250, w: 186, h: 80, layer: "api", step: 1 },
  { id: "db", label: "PostgreSQL", sub: "Supabase", x: 898, y: 234, w: 200, h: 80, layer: "data", step: 2 },
  { id: "auth", label: "Supabase Auth", sub: "signed tokens", x: 284, y: 62, w: 186, h: 72, layer: "data", step: 3 },
  { id: "store", label: "Object storage", sub: "page images", x: 898, y: 62, w: 200, h: 72, layer: "data", step: 3 },
  { id: "worker", label: "Celery worker", sub: "Redis queue", x: 538, y: 432, w: 186, h: 72, layer: "process", step: 4 },
  { id: "gemini", label: "Gemini", sub: "read and classify", x: 898, y: 432, w: 200, h: 72, layer: "ai", step: 4 },
];

export const archEdges: DiagramEdge[] = [
  { id: "e1", path: "M210,290 C242,290 252,274 284,274", label: "requests", lx: 247, ly: 264, step: 0, dur: 2.4 },
  { id: "e2", path: "M470,274 C502,274 512,290 538,290", label: "JWT", lx: 504, ly: 300, step: 1, dur: 2.4 },
  { id: "e3", path: "M724,290 C800,290 826,274 898,274", label: "queries", lx: 811, ly: 266, step: 2, dur: 2.6 },
  { id: "e4", path: "M377,134 C377,178 377,198 377,234", label: "sign in", lx: 390, ly: 190, step: 3, dur: 2.2 },
  { id: "e5", path: "M590,250 C566,180 518,106 470,100", label: "verify token", lx: 566, ly: 158, step: 3, dur: 2.8 },
  { id: "e6", path: "M700,250 C772,214 828,106 898,100", label: "upload", lx: 812, ly: 150, step: 3, dur: 2.8 },
  { id: "e7", path: "M631,330 C631,374 631,396 631,432", label: "queue job", lx: 646, ly: 388, step: 4, dur: 2.2 },
  { id: "e8", path: "M724,468 C796,468 834,468 898,468", label: "model calls", lx: 811, ly: 460, step: 4, dur: 2.4 },
  { id: "e9", path: "M724,450 C824,440 906,398 998,314", label: "writes questions", lx: 880, ly: 416, step: 4, dashed: true, dur: 3.2 },
];

export const archCallout = {
  step: 5,
  title: "Two halves, one database",
  body: "The student side only ever reads. The admin side is the only thing that writes questions, and it runs outside the request cycle so a slow model call never blocks a student sitting a test.",
};

/* ========================================================================== */
/*  5. APPLICATION FLOW                                                       */
/* ========================================================================== */

export interface FlowScreen {
  id: string;
  label: string;
  route: string;
  note: string;
  actor: "visitor" | "student";
  icon: "home" | "pencil" | "chart" | "card" | "layout" | "clock" | "file" | "trend";
}

export const flowScreens: FlowScreen[] = [
  {
    id: "home",
    label: "Landing",
    route: "/",
    actor: "visitor",
    icon: "home",
    note: "Someone arrives with no account and no reason to trust the product yet.",
  },
  {
    id: "demo",
    label: "Demo test",
    route: "/demo",
    actor: "visitor",
    icon: "pencil",
    note: "They can sit a real test immediately. No signup, no email, no payment wall in front of the thing they came to try.",
  },
  {
    id: "result",
    label: "Demo result",
    route: "/demo/result",
    actor: "visitor",
    icon: "chart",
    note: "Scored on the spot with a subject breakdown. This is the first time most students see more than a bare total.",
  },
  {
    id: "enroll",
    label: "Enrol",
    route: "/onboarding",
    actor: "visitor",
    icon: "card",
    note: "Account, plan, confirmation. Access is decided on the server, so the dashboard cannot be reached by editing anything in the browser.",
  },
  {
    id: "dash",
    label: "Dashboard",
    route: "/student",
    actor: "student",
    icon: "layout",
    note: "Their standing so far, what is unlocked, and what the engine suggests doing next.",
  },
  {
    id: "test",
    label: "Sit a test",
    route: "/student/tests/[id]",
    actor: "student",
    icon: "clock",
    note: "Each answer saves as it is picked. The countdown is checked against the server clock, so a refresh or a closed laptop does not buy extra time.",
  },
  {
    id: "report",
    label: "Report",
    route: "/student/tests/[id]/result",
    actor: "student",
    icon: "file",
    note: "Subject by subject, topic by topic, question by question, with the time spent on each. Downloadable as a PDF.",
  },
  {
    id: "progress",
    label: "Progress",
    route: "/student/progress",
    actor: "student",
    icon: "trend",
    note: "The part that answers the question a raw score cannot: is this student actually getting better.",
  },
];

/* ========================================================================== */
/*  6. PDF INGESTION                                                          */
/* ========================================================================== */

export interface PipelineStage {
  id: string;
  label: string;
  detail: string;
  tag: string;
  icon: "upload" | "layers" | "scan" | "split" | "merge" | "recover" | "tag" | "check";
}

export const pipelineStages: PipelineStage[] = [
  {
    id: "upload",
    label: "Upload",
    tag: "100+ papers",
    icon: "upload",
    detail:
      "An admin drops in a hundred or more papers in one go. Each one is a question PDF paired with its solutions PDF. Every file runs its own pipeline, so a single bad paper never stalls the batch.",
  },
  {
    id: "queue",
    label: "Queue",
    tag: "Celery + Redis",
    icon: "layers",
    detail:
      "Extraction takes minutes per paper and costs money per model call, so it never runs inside a web request. Jobs acknowledge late, which means a worker dying halfway through a paper causes it to be redone rather than lost.",
  },
  {
    id: "read",
    label: "Read",
    tag: "text layer",
    icon: "scan",
    detail:
      "The PDF carries its own text layer. That gets read first, before a single vision call is spent. Most of a well produced paper comes out at this stage for nothing.",
  },
  {
    id: "parse",
    label: "Parse",
    tag: "three passes",
    icon: "split",
    detail:
      "Three parsers run separately. One pulls the questions and their options, one pulls the answer key, one pulls the worked solutions. None of them can see what the others found.",
  },
  {
    id: "join",
    label: "Join",
    tag: "on question no.",
    icon: "merge",
    detail:
      "The three pieces are joined on the question number printed on the paper. So a stem, its correct option and its explanation line up because the paper says they do, not because a model guessed they belong together.",
  },
  {
    id: "recover",
    label: "Recover",
    tag: "vision, 300 DPI",
    icon: "recover",
    detail:
      "Only pages holding something that came out broken get re rendered at higher resolution and sent to Gemini. Recovery is targeted at the failures, which keeps the cost small.",
  },
  {
    id: "classify",
    label: "Classify",
    tag: "subject to topic",
    icon: "tag",
    detail:
      "Every question is tagged with subject, chapter, topic, difficulty and an estimated time. Those tags are what the entire student side later selects on.",
  },
  {
    id: "verify",
    label: "Verify",
    tag: "human signoff",
    icon: "check",
    detail:
      "Ten checks, then an independent pass that solves the question again without being shown the answer key, then an admin approves it. Only now does the question exist as far as a student is concerned.",
  },
];

/** The two source documents and the record they become, shown beneath the stages. */
export const recordSources = [
  { id: "qpdf", label: "Question paper PDF", gives: ["number", "stem", "4 options", "page"] },
  { id: "spdf", label: "Solutions PDF", gives: ["answer key", "worked explanation"] },
];

export interface RecordField {
  key: string;
  value: string;
  from: "qpdf" | "spdf" | "ai";
}

export const recordFields: RecordField[] = [
  { key: "question_number", value: "47", from: "qpdf" },
  { key: "stem_text", value: '"A body of mass 2 kg moves..."', from: "qpdf" },
  { key: "options", value: "four options, one flagged correct", from: "qpdf" },
  { key: "answer", value: "option 3, taken from the key", from: "spdf" },
  { key: "explanation", value: "kept word for word, never rewritten", from: "spdf" },
  { key: "subject / chapter / topic", value: "Physics, Laws of Motion, Friction", from: "ai" },
  { key: "difficulty", value: "medium", from: "ai" },
  { key: "estimated_time", value: "75 seconds", from: "ai" },
  { key: "confidence", value: "0.94", from: "ai" },
];

export const recordNote =
  "One record per question number, assembled from two documents that never reference each other. Anything scoring under 0.70 is held back for review rather than published.";

/* ========================================================================== */
/*  7. ADAPTIVE ENGINE                                                        */
/* ========================================================================== */

export const evidenceGates = [
  { value: "~5", label: "tests in", note: "roughly where a student turns fully adaptive" },
  { value: "3", label: "answers on a topic", note: "before that topic's score is trusted" },
  { value: "20", label: "answers in a subject", note: "before adaptive selection switches on" },
];

export interface PoolSegment {
  id: string;
  label: string;
  pct: number;
  color: string;
  blurb: string;
}

/** Validated light-mode categorical palette. Colour tracks the entity. */
export const adaptivePools: PoolSegment[] = [
  { id: "weak", label: "Weak topics", pct: 50, color: "#2a78d6", blurb: "where marks keep getting lost" },
  { id: "recent", label: "Recent mistakes", pct: 20, color: "#eb6834", blurb: "missed in the last few tests" },
  { id: "explore", label: "New ground", pct: 20, color: "#1baf7a", blurb: "topics not seen yet" },
  { id: "maintain", label: "Maintenance", pct: 10, color: "#eda100", blurb: "strong topics, kept warm" },
];

export const baselinePools: PoolSegment[] = [
  { id: "explore", label: "New ground", pct: 30, color: "#1baf7a", blurb: "topics not seen yet" },
  { id: "light", label: "Light targeting", pct: 30, color: "#6250d6", blurb: "a lean, not a verdict" },
  { id: "coverage", label: "Broad coverage", pct: 40, color: "#e87ba4", blurb: "spread across the syllabus" },
];

export const adaptiveNote =
  "Recomputed from the student's own history every time a test is generated. Two students never get the same paper, and neither do two tests for the same student.";

/* ========================================================================== */
/*  8. MILESTONE                                                              */
/* ========================================================================== */

export const milestoneFacts = [
  { value: "180", label: "questions" },
  { value: "45", label: "per subject" },
  { value: "+4 / -1", label: "marking" },
  { value: "720", label: "max marks" },
];

export const milestoneSubjects = ["Physics", "Chemistry", "Botany", "Zoology"];

export const milestonePoints = [
  "The same shape as a real NEET sitting. No curation and no adaptive weighting, because a milestone has to be comparable.",
  "Milestones unlock in order. The next one opens once the previous one is cleared.",
  "The score is scaled to 720 and turned into an All India Rank, placing the student against every NEET candidate nationally rather than just the ones on this platform.",
];

/**
 * Rank outlook card.
 *
 * These are not illustrative numbers. They are what
 * app/air_prediction/service.py's predict_air() actually returned for a real
 * account on 2026-11-28, copied verbatim. The deck is a static offline file
 * with no data binding, so this is the only way to show real output.
 *
 * `widthByPapers` is the shipped interval formula, not an approximation:
 *   width_fraction = max(0.10, 0.45 - 0.05 * papers)
 * which is what makes the band tighten as more full-length papers are sat.
 *
 * Set `available: false` to render the insufficient-data state, which is what
 * the service returns (has_data=False) for an account with no full-length
 * attempt yet.
 */
export const rankOutlook = {
  available: true,
  status: "Building estimate",
  subtitle: "Estimated from this student's full-length assessment history.",
  rankLow: 1540000,
  rankHigh: 2200000,
  percentile: 0.0,
  papersCompleted: 3,
  /** Index 0 is one paper, index 6 is seven. */
  widthByPapers: [0.4, 0.35, 0.3, 0.25, 0.2, 0.15, 0.1],
  note: "Your rank estimate becomes more reliable as you complete more full-length papers.",
  emptyNote:
    "Sit one full-length paper to generate a first estimate. Partial practice sets are not comparable to a real sitting.",
};

export const rankNote =
  "Shown as a band rather than a single number, and the band tightens as the student sits more full length papers.";

/* ========================================================================== */
/*  9. CONCLUSION                                                             */
/* ========================================================================== */

export const contributions = [
  "Designed and built both halves: the ingestion pipeline and the student platform.",
  "An extraction pipeline that joins three independently parsed documents on printed question numbers rather than trusting a model.",
  "An adaptive selection engine that refuses to act until it has enough evidence to be right.",
  "Server authoritative scoring, timing and access, so none of it can be changed from the browser.",
];

export const closing = {
  headline: "A score tells a student what happened. This tells them what to do next.",
  body: "Thank you.",
};

/* ========================================================================== */
/*  SECTIONS AND SPEAKER NOTES                                                */
/* ========================================================================== */

export type SectionKind =
  | "hero"
  | "problem"
  | "product"
  | "architecture"
  | "appflow"
  | "pipeline"
  | "adaptive"
  | "milestone"
  | "closing";

/**
 * A live-app break that follows a section. The deck does not navigate
 * anywhere; this is a cue for the presenter to switch to the browser, and it
 * is surfaced in presenter mode and in SPEAKER_NOTES.md so the timing stays
 * honest about the minutes spent outside the deck.
 */
export interface DemoBreak {
  label: string;
  seconds: number;
  url: string;
  steps: string[];
}

export interface Section {
  id: string;
  kind: SectionKind;
  label: string;
  steps: number;
  seconds: number;
  notes: string[];
  demoAfter?: DemoBreak;
}

export const sections: Section[] = [
  {
    id: "hero",
    kind: "hero",
    label: "Intro",
    steps: 2,
    seconds: 15,
    notes: [
      "This is ConceptDNA, an adaptive NEET preparation platform I built end to end.",
      "About twenty students are testing on it, against a bank of roughly six thousand verified questions.",
      "I will walk through how it works, and stop twice along the way to show you the real thing running.",
    ],
  },
  {
    id: "problem",
    kind: "problem",
    label: "Problem",
    steps: 4,
    seconds: 25,
    notes: [
      "NEET is moving to computer based testing over the next few years. Students who have only ever practised on paper are going to sit it on a screen.",
      "And there is very little built for that. Plenty of video libraries and PDF dumps, but very few platforms that actually run the test, mark it, and tell the student what to do next.",
      "The bigger problem is what a student gets back. They finish a mock, they see four eighty out of seven twenty, and that is it. One static number.",
      "That gap is the whole product. Same attempt, turned into something per topic, with a direction attached.",
    ],
  },
  {
    id: "product",
    kind: "product",
    label: "Product",
    steps: 3,
    seconds: 15,
    notes: [
      "There are two sides to the product.",
      "The student sits tests and gets a report broken down by subject, topic and time spent on each question.",
      "The admin uploads paper PDFs in bulk, watches them move through extraction, then reviews and approves what came out. Nothing reaches a student before that approval.",
    ],
  },
  {
    id: "architecture",
    kind: "architecture",
    label: "Architecture",
    steps: 6,
    seconds: 30,
    notes: [
      "Here is how it is put together.",
      "The browser only ever talks to the Next.js app. The fetching happens server side, so no key or token is exposed to the client.",
      "Next.js calls a FastAPI backend with the student's signed token. The backend verifies that token itself and then loads the profile from Postgres. Role and access are read from the database, never from the token.",
      "Supabase handles auth and stores the page images. Everything else lives in Postgres.",
      "And underneath there is a Celery worker on a Redis queue, which is what talks to Gemini and writes new questions in.",
      "So two halves sharing one database. The student side only reads. The admin side is the only writer, and it runs outside the request cycle so a slow model call never blocks someone sitting a test.",
    ],
  },
  {
    id: "appflow",
    kind: "appflow",
    label: "Journey",
    steps: 9,
    seconds: 22,
    notes: [
      "This is the actual path through the application.",
      "Someone lands with no account and no reason to trust it yet.",
      "So they can sit a real test straight away. No signup, no email, nothing in front of the thing they came to try.",
      "It is scored immediately with a subject breakdown, which for most students is already more than they normally get.",
      "Then they enrol. Access is decided on the server, so the dashboard cannot be reached by editing anything in the browser.",
      "The dashboard shows where they stand and what the engine suggests next.",
      "They sit a test. Answers save as they are picked, and the countdown is checked against the server clock, so closing the laptop does not buy extra time.",
      "They get a full report, subject by subject and question by question, with time spent on each.",
      "And progress is the screen that answers the thing a raw score cannot: are they actually getting better.",
      "Rather than describe it, let me show you the real thing.",
    ],
    demoAfter: {
      label: "LIVE: the student side",
      seconds: 50,
      url: "https://concept-dna-eta.vercel.app/demo",
      steps: [
        "Switch to the tab already sitting on /demo. Say: no account, no email, straight into a real test.",
        "Type a name, press Start. The questions are real ones from the bank, not samples.",
        "Point at the timer. Say: that countdown is checked against the server, so closing the laptop does not buy more time.",
        "Point at the question palette on the right, then answer one question and press Save and Next. Say: every answer saves as it is picked.",
        "Press Submit Test. Land on the result and point at the subject breakdown.",
        "Say: that breakdown is the thing a raw score never gives you. Then switch back to the deck.",
      ],
    },
  },
  {
    id: "pipeline",
    kind: "pipeline",
    label: "Ingestion",
    steps: 9,
    seconds: 32,
    notes: [
      "None of that works without questions, so this is the admin side.",
      "An admin drops in a hundred or more NEET papers in one go, each a question PDF with its solutions PDF.",
      "That goes onto a Celery queue backed by Redis. Extraction takes minutes and costs money per call, so it never runs inside a web request.",
      "The worker reads the PDF's own text layer first, before spending a single vision call.",
      "Then three parsers run separately. One for questions, one for the answer key, one for the worked solutions. None of them sees what the others found.",
      "Those get joined on the question number printed on the paper. The stem, the right option and the explanation line up because the paper says so, not because a model guessed.",
      "Only the pages that came out broken get re rendered at higher resolution and sent to Gemini, so recovery stays cheap.",
      "Then each question gets tagged with subject, chapter, topic, difficulty and an estimated time.",
      "And finally it is verified and approved. Anything under nought point seven confidence is held for review. That is where the admin's job ends and the student's begins.",
      "Here is that running for real.",
    ],
    demoAfter: {
      label: "LIVE: the admin side",
      seconds: 45,
      url: "/admin/question-papers",
      steps: [
        "Switch to the admin tab, which is already logged in. Do not log in on stage.",
        "Point at the two file pickers. Say: a question paper and its answer key go in as a pair, and the pairing is what makes the mapping possible.",
        "Point at the standard and extraction engine selectors.",
        "Scroll to Past ingestion jobs. Point at a succeeded row: sixteen of sixteen pages, a hundred and eighty questions.",
        "Say: that is one paper turned into a hundred and eighty mapped, verified questions without anyone typing them.",
        "Switch back to the deck.",
      ],
    },
  },
  {
    id: "adaptive",
    kind: "adaptive",
    label: "Adaptive",
    steps: 4,
    seconds: 28,
    notes: [
      "Now the part that makes it adaptive.",
      "The first few tests are not personalised. They are building evidence. Three answers before a topic's score counts for anything, twenty in a subject before selection switches over. In practice that is about five tests in.",
      "Before that point the paper is broad. Coverage across the syllabus, some new ground, a light lean towards weak areas.",
      "After it, the weighting flips. Half the paper comes from topics they keep failing, twenty percent from questions they recently got wrong, twenty percent new ground, and ten percent from strong topics just to keep them warm.",
    ],
  },
  {
    id: "milestone",
    kind: "milestone",
    label: "Milestone",
    steps: 4,
    seconds: 18,
    notes: [
      "Then milestone papers, which are deliberately the opposite of adaptive.",
      "A hundred and eighty questions, forty five per subject, plus four minus one, out of seven twenty. The exact shape of a real NEET sitting, because a milestone has to be comparable.",
      "They unlock in order, so the next opens once the previous is cleared.",
      "And the score becomes an All India Rank, placing them against every NEET candidate in the country. It is shown as a band that tightens as they sit more full length papers.",
    ],
  },
  {
    id: "closing",
    kind: "closing",
    label: "Close",
    steps: 2,
    seconds: 12,
    notes: [
      "So, end to end: the ingestion pipeline, the testing platform, the scoring, and the engine that decides the next paper.",
      "A score tells a student what happened. This tells them what to do next. Thank you, and happy to go deeper on any of it.",
    ],
  },
];

export const totalSteps = sections.reduce((n, s) => n + s.steps, 0);
