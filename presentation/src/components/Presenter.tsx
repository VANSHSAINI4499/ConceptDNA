import { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { PRESENTER, sections, type Section } from "../content";

function format(seconds: number): string {
  const sign = seconds < 0 ? "-" : "";
  const abs = Math.abs(seconds);
  const m = Math.floor(abs / 60);
  const s = abs % 60;
  return `${sign}${m}:${s.toString().padStart(2, "0")}`;
}

/**
 * Corner overlay: speaker notes for the current section plus the talk
 * countdown. Toggled with P, so it is never on screen unless you ask for it.
 * The timer keeps running while hidden — opening it mid-talk shows the real
 * elapsed time, not a fresh one.
 */
export default function Presenter({
  visible,
  section,
  sectionIndex,
}: {
  visible: boolean;
  section: Section;
  sectionIndex: number;
}) {
  const [remaining, setRemaining] = useState(PRESENTER.talkSeconds);
  const [running, setRunning] = useState(false);
  const intervalRef = useRef<number | null>(null);

  useEffect(() => {
    if (!running) return;
    intervalRef.current = window.setInterval(() => setRemaining((r) => r - 1), 1000);
    return () => {
      if (intervalRef.current !== null) window.clearInterval(intervalRef.current);
    };
  }, [running]);

  const reset = useCallback(() => {
    setRunning(false);
    setRemaining(PRESENTER.talkSeconds);
  }, []);

  // Cumulative budget up to and including this section, so you can tell at a
  // glance whether you are ahead or behind the plan.
  const budgetSoFar = sections
    .slice(0, sectionIndex + 1)
    .reduce((n, s) => n + s.seconds + (s.demoAfter?.seconds ?? 0), 0);
  const elapsed = PRESENTER.talkSeconds - remaining;
  const drift = elapsed - budgetSoFar;

  if (!visible) return null;

  return (
    <motion.aside
      className="presenter"
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
    >
      <div className="presenter-head">
        <div className="presenter-timer" data-low={remaining <= 30}>
          {format(remaining)}
        </div>
        <div className="presenter-meta">
          <strong>{section.label}</strong>
          <br />
          budget ~{section.seconds}s · {drift === 0 || !running ? "on plan" : drift > 0 ? `${drift}s behind` : `${-drift}s ahead`}
        </div>
      </div>

      <div className="presenter-body">
        <ul>
          {section.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>

        {/* The deck does not move during a demo, so this is the only thing
            reminding you to leave it. It is styled loudly on purpose. */}
        {section.demoAfter && (
          <div className="presenter-demo">
            <div className="presenter-demo-head">
              {section.demoAfter.label}
              <span>{section.demoAfter.seconds}s</span>
            </div>
            <div className="presenter-demo-url">{section.demoAfter.url}</div>
            <ol>
              {section.demoAfter.steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </div>
        )}
      </div>

      <div className="presenter-ctl">
        <button className="presenter-btn" type="button" onClick={() => setRunning((r) => !r)}>
          {running ? "Pause" : remaining === PRESENTER.talkSeconds ? "Start" : "Resume"}
        </button>
        <button className="presenter-btn" type="button" onClick={reset}>
          Reset
        </button>
      </div>
    </motion.aside>
  );
}
