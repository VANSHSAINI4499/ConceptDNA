// Canonical timestamp formatting for every test-session display (Home's
// Recent Tests, Test History, Performance's Score Trend, Progress).
//
// Root cause this exists to fix: the exact same "new Date(x).toLocaleString(...)"
// call produces DIFFERENT output depending on where it executes. Test
// History runs inside a "use client" component, so it formats in the
// visitor's own browser timezone. The dashboard (Home) is a Server
// Component — its formatting runs once on the Node server process during
// SSR, in *that machine's* timezone (commonly UTC in production), not the
// visitor's. Same UTC timestamp, same formatting code, two different
// answers — a ~5:30 gap for an IST visitor, which is exactly the reported
// bug.
//
// Fix: stop depending on the executing runtime's local timezone entirely.
// Every call here passes an explicit IANA `timeZone`, so the output is
// byte-identical whether it runs on the server or in the browser. The
// product has no per-student timezone preference field (see
// ProfileResponse) and is India-only (NEET, INR billing, MSG91 SMS), so
// IST is the one fixed display timezone rather than left to guess the
// runtime's local setting.
const DISPLAY_TIME_ZONE = "Asia/Kolkata";

// The canonical timestamp for a test session everywhere it's displayed:
// Test.created_at, exactly as Test History already reads it (see
// history-client.tsx) — never recomputed or read from a different field
// on another page for the same session.
export function formatTestDateTime(isoString: string): string {
  try {
    return new Date(isoString).toLocaleString("en-US", {
      timeZone: DISPLAY_TIME_ZONE,
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return isoString;
  }
}

// Compact form (no year/time) for tight spaces — e.g. chart x-axis labels
// — but the same timezone, so the date itself never disagrees with the
// full form above.
export function formatTestDateShort(isoString: string): string {
  try {
    return new Date(isoString).toLocaleDateString("en-US", {
      timeZone: DISPLAY_TIME_ZONE,
      month: "short",
      day: "numeric",
    });
  } catch {
    return isoString;
  }
}
