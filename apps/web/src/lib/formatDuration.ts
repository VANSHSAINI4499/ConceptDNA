// Single source of truth for rendering a duration in seconds as "1h 15m 0s"
// (and its shorter forms). Previously three near-identical copies existed
// (student/history/history-client.tsx, student/tests/[id]/result/page.tsx,
// and Python's app/tests/pdf.py's _format_duration) and had drifted: the
// history-page copy dropped the hours component entirely, so the same
// attempt's duration rendered differently on the two pages. The Python
// copy can't share this one across the language boundary, but the two
// TypeScript copies now do.
export function formatDuration(totalSeconds: number): string {
  const hrs = Math.floor(totalSeconds / 3600);
  const mins = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;
  if (hrs > 0) return `${hrs}h ${mins}m ${secs}s`;
  if (mins > 0) return `${mins}m ${secs}s`;
  return `${secs}s`;
}
