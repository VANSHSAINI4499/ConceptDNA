import { useCallback, useEffect, useMemo, useState } from "react";
import { sections } from "../content";

export interface DeckPosition {
  sectionIndex: number;
  step: number;
}

/**
 * The whole deck is one flat list of steps. Section 3 step 2 is just index 9.
 * Advancing is `index + 1` whether that stays inside a section or crosses into
 * the next one, which is exactly the behaviour asked for: one key press reveals
 * the next thing, and only rolls over to the next section once the current one
 * is fully revealed.
 */
export function useDeck() {
  const flat = useMemo<DeckPosition[]>(
    () =>
      sections.flatMap((section, sectionIndex) =>
        Array.from({ length: section.steps }, (_, step) => ({ sectionIndex, step })),
      ),
    [],
  );

  /** First flat index of each section — used for jumping from the rail. */
  const sectionStarts = useMemo<number[]>(() => {
    const starts: number[] = [];
    let running = 0;
    for (const section of sections) {
      starts.push(running);
      running += section.steps;
    }
    return starts;
  }, []);

  const [index, setIndex] = useState(0);

  const next = useCallback(() => setIndex((i) => Math.min(i + 1, flat.length - 1)), [flat.length]);
  const prev = useCallback(() => setIndex((i) => Math.max(i - 1, 0)), []);

  /** Jumping lands on a section's first step, never mid-reveal. */
  const goToSection = useCallback(
    (sectionIndex: number) => setIndex(sectionStarts[sectionIndex] ?? 0),
    [sectionStarts],
  );

  const position = flat[index] ?? { sectionIndex: 0, step: 0 };

  return {
    index,
    total: flat.length,
    position,
    section: sections[position.sectionIndex],
    sectionStarts,
    next,
    prev,
    goToSection,
  };
}

/** Fullscreen toggle, kept out of the component so App stays about the deck. */
export function useFullscreen() {
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const onChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  const toggle = useCallback(() => {
    // Both calls reject when the gesture isn't trusted (e.g. a synthetic
    // event); swallowing keeps a failed toggle from breaking navigation.
    if (document.fullscreenElement) {
      void document.exitFullscreen().catch(() => {});
    } else {
      void document.documentElement.requestFullscreen().catch(() => {});
    }
  }, []);

  return { isFullscreen, toggle };
}
