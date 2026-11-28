import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  CreditCard,
  FileText,
  Gauge,
  Home,
  Layers,
  LayoutDashboard,
  Merge,
  Monitor,
  PencilLine,
  ScanLine,
  Search,
  Split,
  Sparkles,
  Tag,
  TrendingUp,
  Upload,
} from "lucide-react";
import Reveal from "./Reveal";
import StackedBar from "./StackedBar";
import ArchDiagram, { ArchLegend } from "./ArchDiagram";
import RankOutlook from "./RankOutlook";
import { BrowserFrame, Photo } from "./Media";
import {
  PRESENTER,
  adaptiveNote,
  adaptivePools,
  archCallout,
  baselinePools,
  closing,
  contributions,
  evidenceGates,
  flowScreens,
  media,
  milestoneFacts,
  milestonePoints,
  milestoneSubjects,
  pipelineStages,
  problemBeats,
  problemContrast,
  productPanels,
  recordFields,
  recordNote,
  recordSources,
  titleStats,
} from "../content";

interface StepProps {
  step: number;
}

const ICONS = {
  monitor: Monitor,
  search: Search,
  gauge: Gauge,
  home: Home,
  pencil: PencilLine,
  chart: BarChart3,
  card: CreditCard,
  layout: LayoutDashboard,
  clock: Clock,
  file: FileText,
  trend: TrendingUp,
  upload: Upload,
  layers: Layers,
  scan: ScanLine,
  split: Split,
  merge: Merge,
  recover: Sparkles,
  tag: Tag,
  check: CheckCircle2,
} as const;

function Head({ eyebrow, title }: { eyebrow: string; title: string }) {
  return (
    <div className="section-head">
      <Reveal show>
        <div className="eyebrow">{eyebrow}</div>
      </Reveal>
      <Reveal show delay={0.06}>
        <h2>{title}</h2>
      </Reveal>
    </div>
  );
}

/* ========================= 1. HERO ========================= */

export function HeroSection({ step }: StepProps) {
  return (
    <div className="slide">
      <div className="hero">
        <div className="hero-copy">
          <Reveal show>
            <div className="eyebrow">Technical walkthrough</div>
          </Reveal>
          <Reveal show delay={0.08}>
            <h1>
              Concept<span className="mark">DNA</span>
            </h1>
          </Reveal>
          <Reveal show={step >= 1}>
            <p className="hero-lede">{PRESENTER.tagline}</p>
          </Reveal>
          <Reveal show={step >= 1} delay={0.08}>
            <div className="byline">
              <strong>{PRESENTER.name}</strong>
              {PRESENTER.university && (
                <>
                  <span className="byline-sep">/</span>
                  <span>{PRESENTER.university}</span>
                </>
              )}
            </div>
          </Reveal>
          <Reveal show={step >= 1} delay={0.16}>
            <div className="stat-row">
              {titleStats.map((stat) => (
                <div key={stat.label}>
                  <div className="stat-value">{stat.value}</div>
                  <div className="stat-label">{stat.label}</div>
                </div>
              ))}
            </div>
          </Reveal>
        </div>

        <motion.div
          initial={{ opacity: 0, scale: 1.04 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
        >
          <BrowserFrame
            src={media.heroPhoto}
            route=""
            wire="landing"
            alt="The ConceptDNA landing page"
            ratio={media.heroRatio}
            fit="contain"
          />
        </motion.div>
      </div>
    </div>
  );
}

/* ========================= 2. PROBLEM ========================= */

export function ProblemSection({ step }: StepProps) {
  return (
    <div className="slide">
      <Head eyebrow="Why this exists" title="The exam is changing. The feedback never did." />

      <div className="beats">
        {problemBeats.map((beat, i) => {
          const Icon = ICONS[beat.icon];
          return (
            <Reveal key={beat.title} show={step >= i + 1} delay={0.04}>
              <div className="beat" data-i={i}>
                <div className="beat-icon">
                  <Icon size={20} strokeWidth={1.8} aria-hidden />
                </div>
                <div className="beat-tag">{beat.tag}</div>
                <h3>{beat.title}</h3>
                <p>{beat.body}</p>
              </div>
            </Reveal>
          );
        })}
      </div>

      <Reveal show={step >= 3} delay={0.14}>
        <div className="transform">
          <div>
            <div className="transform-label">{problemContrast.before.label}</div>
            <div className="dead-score">
              <span className="dead-score-value">{problemContrast.before.value}</span>
              <span className="dead-score-unit">{problemContrast.before.unit}</span>
            </div>
            <div className="transform-note">{problemContrast.before.note}</div>
          </div>

          <div className="transform-arrow">
            <ArrowRight size={22} strokeWidth={1.6} aria-hidden />
          </div>

          <div>
            <div className="transform-label">{problemContrast.after.label}</div>
            <div className="topic-rows">
              {problemContrast.after.topics.map((topic, i) => (
                <div key={topic.name} className="topic-row">
                  <span className="topic-name">{topic.name}</span>
                  <div className="topic-bar">
                    <motion.div
                      className="topic-fill"
                      data-state={topic.state}
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: topic.pct / 100 }}
                      transition={{ duration: 0.7, delay: 0.25 + i * 0.1, ease: [0.22, 1, 0.36, 1] }}
                    />
                  </div>
                  <span className="topic-pct">{topic.pct}%</span>
                </div>
              ))}
            </div>
            <div className="transform-note">{problemContrast.after.note}</div>
          </div>
        </div>
      </Reveal>
    </div>
  );
}

/* ========================= 3. PRODUCT ========================= */

export function ProductSection({ step }: StepProps) {
  return (
    <div className="slide">
      <Head eyebrow="The product" title="Two sides, one question bank between them." />

      <div className="product-grid">
        {productPanels.map((panel) => (
          <Reveal key={panel.id} show={step >= panel.step} delay={0.05}>
            <div className="product-panel">
              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={step >= panel.step ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
                transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
              >
                <BrowserFrame
                  src={panel.shot}
                  route={panel.route}
                  wire={panel.wire}
                  alt={`${panel.audience} view of ConceptDNA`}
                />
              </motion.div>

              <div className="product-meta">
                <span className="audience-badge" data-a={panel.audience}>
                  {panel.audience}
                </span>
              </div>
              <h3>{panel.title}</h3>
              <p>{panel.body}</p>
            </div>
          </Reveal>
        ))}
      </div>
    </div>
  );
}

/* ========================= 4. ARCHITECTURE ========================= */

export function ArchitectureSection({ step }: StepProps) {
  return (
    <div className="slide">
      <Head eyebrow="Architecture" title="How the pieces fit together." />

      <div className="arch-wrap">
        <ArchLegend />
        <div className="arch-canvas">
          <ArchDiagram step={step} />
          <Reveal show={step >= archCallout.step} className="callout glass">
            <h3>{archCallout.title}</h3>
            <p>{archCallout.body}</p>
          </Reveal>
        </div>
      </div>
    </div>
  );
}

/* ========================= 5. APPLICATION FLOW ========================= */

export function AppFlowSection({ step }: StepProps) {
  const activeIndex = step - 1;
  const active = flowScreens[activeIndex];
  const progress = Math.max(0, Math.min(1, (activeIndex + 0.5) / (flowScreens.length - 1)));

  return (
    <div className="slide">
      <Head eyebrow="The journey" title="What a student actually walks through." />

      <div className="journey">
        <div className="journey-track">
          <div className="journey-line" />
          <motion.div
            className="journey-line-fill"
            initial={false}
            animate={{ scaleX: activeIndex < 0 ? 0 : progress }}
            transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          />

          {flowScreens.map((screen, i) => {
            const state = i === activeIndex ? "active" : i < activeIndex ? "done" : "todo";
            const Icon = ICONS[screen.icon];
            return (
              <div key={screen.id} className="journey-stop" data-state={state} data-actor={screen.actor}>
                <motion.div
                  className="journey-marker"
                  initial={false}
                  animate={{ scale: state === "active" ? 1.14 : 1 }}
                  transition={{ type: "spring", stiffness: 380, damping: 26 }}
                >
                  <Icon size={17} strokeWidth={1.9} aria-hidden />
                </motion.div>
                <div className="journey-label">{screen.label}</div>
                <div className="journey-route">{screen.route}</div>
              </div>
            );
          })}
        </div>

        <div className="journey-actors">
          <span className="actor-key">
            <span className="actor-dot" style={{ background: "var(--clay)" }} />
            no account yet
          </span>
          <span className="actor-key">
            <span className="actor-dot" style={{ background: "var(--green)" }} />
            enrolled student
          </span>
        </div>

        <div className="detail-panel">
          {active ? (
            <motion.div
              key={active.id}
              style={{ display: "flex", gap: "calc(var(--u) * 1)", alignItems: "flex-start" }}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
            >
              <span className="detail-route">{active.route}</span>
              <p>{active.note}</p>
            </motion.div>
          ) : (
            <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              Eight screens, and the first real test happens before anyone is asked for an email.
            </motion.p>
          )}
        </div>
      </div>
    </div>
  );
}

/* ========================= 6. PDF INGESTION ========================= */

export function PipelineSection({ step }: StepProps) {
  const activeIndex = step - 1;
  const active = pipelineStages[activeIndex];

  return (
    <div className="slide">
      <Head eyebrow="Admin side" title="Paper PDFs in, a verified question bank out." />

      <div className="pipe-wrap">
        <div className="pipe-track">
          {pipelineStages.map((stage, i) => {
            const state = i === activeIndex ? "active" : i < activeIndex ? "done" : "todo";
            const Icon = ICONS[stage.icon];
            return (
              <motion.div
                key={stage.id}
                className="pipe-node"
                data-state={state}
                initial={false}
                animate={{ y: state === "active" ? -5 : 0 }}
                transition={{ type: "spring", stiffness: 360, damping: 28 }}
              >
                <div className="pipe-icon">
                  <Icon size={16} strokeWidth={1.9} aria-hidden />
                </div>
                <div className="pipe-label">{stage.label}</div>
                <span className="pipe-tag">{stage.tag}</span>
              </motion.div>
            );
          })}
        </div>

        <div className="pipe-lower">
          <div className="pipe-detail">
            {active ? (
              <motion.div
                key={active.id}
                style={{ display: "flex", gap: "calc(var(--u) * 0.9)", alignItems: "flex-start" }}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
              >
                <span className="pipe-detail-num">{String(activeIndex + 1).padStart(2, "0")}</span>
                <p>{active.detail}</p>
              </motion.div>
            ) : (
              <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                Every stage is allowed to refuse. Nothing moves forward just because the stage before
                it stayed quiet.
              </motion.p>
            )}
          </div>

          <Reveal show={step >= 5} delay={0.05}>
            <div>
              <div className="rec-sources">
                {recordSources.map((src) => (
                  <div key={src.id} className="rec-src" data-kind={src.id}>
                    <div className="rec-src-label">{src.label}</div>
                    <div className="rec-src-gives">
                      {src.gives.map((g) => (
                        <span key={g} className="rec-chip">
                          {g}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              <div className="rec-record">
                {recordFields.map((field, i) => (
                  <motion.div
                    key={field.key}
                    className="rec-row"
                    data-from={field.from}
                    initial={{ opacity: 0, x: 12 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.3, delay: 0.1 + i * 0.03 }}
                  >
                    <span className="rec-key">{field.key}</span>
                    <span className="rec-val">{field.value}</span>
                  </motion.div>
                ))}
              </div>

              <div className="rec-note">{recordNote}</div>
            </div>
          </Reveal>
        </div>
      </div>
    </div>
  );
}

/* ========================= 7. ADAPTIVE ENGINE ========================= */

export function AdaptiveSection({ step }: StepProps) {
  return (
    <div className="slide">
      <Head eyebrow="Student side" title="Where each question in the next test comes from." />

      <Reveal show={step >= 1}>
        <div className="gates-row">
          {evidenceGates.map((gate) => (
            <div key={gate.label} className="gate-stat">
              <div className="gate-stat-value">{gate.value}</div>
              <div className="gate-stat-label">{gate.label}</div>
              <div className="gate-stat-note">{gate.note}</div>
            </div>
          ))}
        </div>
      </Reveal>

      <Reveal show={step >= 2}>
        <div className="chart-card">
          <StackedBar
            title="Before there is enough evidence"
            when="baseline split"
            segments={baselinePools}
            animate={step >= 2}
          />
        </div>
      </Reveal>

      <Reveal show={step >= 3} delay={0.08}>
        <div className="chart-card">
          <StackedBar
            title="Once the profile is trusted"
            when="adaptive split"
            segments={adaptivePools}
            animate={step >= 3}
          />
        </div>
      </Reveal>

      <Reveal show={step >= 3} delay={0.3}>
        <p style={{ fontSize: "calc(var(--u) * 0.92)", maxWidth: "calc(var(--u) * 54)" }}>
          {adaptiveNote}
        </p>
      </Reveal>
    </div>
  );
}

/* ========================= 8. MILESTONE ========================= */

export function MilestoneSection({ step }: StepProps) {
  return (
    <div className="slide">
      <Head eyebrow="Student side" title="The milestone paper is deliberately not personalised." />

      <div className="scorecard">
        <Reveal show={step >= 1}>
          <div className="score-sheet">
            <div className="score-head">
              <span className="score-head-title">Milestone paper</span>
              <span className="score-head-meta">NEET format</span>
            </div>
            <div className="score-subjects">
              {milestoneSubjects.map((subject, i) => (
                <motion.div
                  key={subject}
                  className="score-subject"
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.34, delay: 0.1 + i * 0.07 }}
                >
                  <span>{subject}</span>
                  <span className="score-subject-q">45 Q</span>
                </motion.div>
              ))}
            </div>
            <div className="score-total">
              <span className="score-total-label">180 questions, +4 / -1</span>
              <span className="score-total-value">720</span>
            </div>
          </div>
        </Reveal>

        <div>
          <Reveal show={step >= 1} delay={0.1}>
            <div className="ms-facts">
              {milestoneFacts.map((fact) => (
                <div key={fact.label}>
                  <div className="ms-fact-value">{fact.value}</div>
                  <div className="ms-fact-label">{fact.label}</div>
                </div>
              ))}
            </div>
          </Reveal>

          <div className="ms-points">
            {milestonePoints.map((point, i) => (
              <Reveal key={point} show={step >= 2} delay={0.07 * i}>
                <div className="ms-point">
                  <CheckCircle2 className="ms-point-mark" size={15} strokeWidth={2} aria-hidden />
                  <span>{point}</span>
                </div>
              </Reveal>
            ))}
          </div>

          <Reveal show={step >= 3} delay={0.08}>
            <RankOutlook />
          </Reveal>
        </div>
      </div>
    </div>
  );
}

/* ========================= 9. CLOSING ========================= */

export function ClosingSection({ step }: StepProps) {
  return (
    <div className="slide">
      <div className="closing">
        <div className="closing-copy">
          <Reveal show>
            <div className="eyebrow">In summary</div>
          </Reveal>
          <Reveal show delay={0.08}>
            <h2>{closing.headline}</h2>
          </Reveal>
          <Reveal show delay={0.16}>
            <div className="contrib">
              {contributions.map((item, i) => (
                <motion.div
                  key={item}
                  className="contrib-item"
                  initial={{ opacity: 0, x: -8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.36, delay: 0.25 + i * 0.08 }}
                >
                  <CheckCircle2 className="contrib-mark" size={15} strokeWidth={2} aria-hidden />
                  <span>{item}</span>
                </motion.div>
              ))}
            </div>
          </Reveal>
          <Reveal show={step >= 1} delay={0.1}>
            <div>
              <div className="thanks">{closing.body}</div>
              <div className="byline" style={{ marginTop: "calc(var(--u) * 0.5)" }}>
                <strong>{PRESENTER.name}</strong>
                {PRESENTER.university && (
                  <>
                    <span className="byline-sep">/</span>
                    <span>{PRESENTER.university}</span>
                  </>
                )}
              </div>
            </div>
          </Reveal>
        </div>

        <motion.div
          initial={{ opacity: 0, scale: 1.04 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
        >
          <Photo
            src={media.closingPhoto}
            alt="A study desk"
            aspect="4 / 4.2"
            hint="Drop a closing photograph at public/photos/closing-desk.jpg"
          />
        </motion.div>
      </div>
    </div>
  );
}
