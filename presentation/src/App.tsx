import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import ProgressRail from "./components/ProgressRail";
import Presenter from "./components/Presenter";
import {
  AdaptiveSection,
  AppFlowSection,
  ArchitectureSection,
  ClosingSection,
  HeroSection,
  MilestoneSection,
  PipelineSection,
  ProblemSection,
  ProductSection,
} from "./components/Sections";
import { useDeck, useFullscreen } from "./lib/useDeck";
import type { SectionKind } from "./content";

function renderSection(kind: SectionKind, step: number) {
  switch (kind) {
    case "hero":
      return <HeroSection step={step} />;
    case "problem":
      return <ProblemSection step={step} />;
    case "product":
      return <ProductSection step={step} />;
    case "architecture":
      return <ArchitectureSection step={step} />;
    case "appflow":
      return <AppFlowSection step={step} />;
    case "pipeline":
      return <PipelineSection step={step} />;
    case "adaptive":
      return <AdaptiveSection step={step} />;
    case "milestone":
      return <MilestoneSection step={step} />;
    case "closing":
      return <ClosingSection step={step} />;
  }
}

export default function App() {
  const { position, section, next, prev, goToSection } = useDeck();
  const { toggle: toggleFullscreen } = useFullscreen();
  const [presenterOpen, setPresenterOpen] = useState(false);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      // Never hijack a key the presenter meant for a focused control.
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) return;

      switch (event.key) {
        case "ArrowRight":
        case " ":
        case "PageDown":
          event.preventDefault();
          next();
          break;
        case "ArrowLeft":
        case "PageUp":
          event.preventDefault();
          prev();
          break;
        case "p":
        case "P":
          event.preventDefault();
          setPresenterOpen((open) => !open);
          break;
        case "f":
        case "F":
          event.preventDefault();
          toggleFullscreen();
          break;
        default:
          break;
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [next, prev, toggleFullscreen]);

  return (
    <>
      {/* Background lives outside .deck so a section cross-fade never touches it. */}
      <div className="bg-layer bg-wash" />
      <div className="bg-layer bg-grid" />

      <div className="deck">
      <main className="stage">
        {/* Keyed on the section only: steps animate inside a section, and the
            cross-fade fires just when the section itself changes. */}
        <AnimatePresence mode="wait">
          <motion.div
            key={section.id}
            style={{ width: "100%", height: "100%", display: "flex", justifyContent: "center" }}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
          >
            {renderSection(section.kind, position.step)}
          </motion.div>
        </AnimatePresence>
      </main>

      <ProgressRail sectionIndex={position.sectionIndex} step={position.step} onJump={goToSection} />

      <Presenter visible={presenterOpen} section={section} sectionIndex={position.sectionIndex} />

      {!presenterOpen && (
        <div className="hint">
          <span>
            <kbd>→</kbd>
            <kbd>space</kbd> next
          </span>
          <span>
            <kbd>←</kbd> back
          </span>
          <span>
            <kbd>P</kbd> notes
          </span>
          <span>
            <kbd>F</kbd> fullscreen
          </span>
        </div>
      )}
      </div>
    </>
  );
}
