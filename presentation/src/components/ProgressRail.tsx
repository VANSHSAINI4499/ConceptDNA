import { motion } from "framer-motion";
import { sections } from "../content";

interface ProgressRailProps {
  sectionIndex: number;
  step: number;
  onJump: (sectionIndex: number) => void;
}

export default function ProgressRail({ sectionIndex, step, onJump }: ProgressRailProps) {
  return (
    <nav className="rail" aria-label="Sections">
      {sections.map((section, i) => {
        const state = i === sectionIndex ? "active" : i < sectionIndex ? "done" : "todo";
        // Within the current section the bar fills as you reveal it; a
        // finished section stays full, an unvisited one stays empty.
        const fill = state === "done" ? 1 : state === "active" ? (step + 1) / section.steps : 0;
        return (
          <button
            key={section.id}
            className="rail-item"
            data-state={state}
            onClick={() => onJump(i)}
            type="button"
            title={`${section.label} — ~${section.seconds}s`}
          >
            <div className="rail-bar">
              <motion.div
                className="rail-fill"
                initial={false}
                animate={{ scaleX: fill }}
                transition={{ duration: 0.3, ease: "easeOut" }}
              />
            </div>
            <span className="rail-label">{section.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
