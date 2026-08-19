import React from "react";
import Button from "../Button";
import QuestionChip from "../QuestionChip";
import HelixProgress from "../HelixProgress";
import Input from "../Input";
import Select from "../Select";
import { PipelineStatusBadge, QuestionStatusBadge, AttemptStatusBadge, ConfidenceBadge } from "../status/StatusBadges";
import { Checkbox, Radio, Switch } from "../forms/FormControls";
import { ProgressRing, DonutChart } from "../dataviz/DataVizCharts";

const meta = {
  title: "Design System / Overview",
  component: Button,
};

export default meta;

export const ComponentShowcase = () => {
  return (
    <div className="p-8 max-w-5xl mx-auto space-y-12 bg-paper text-ink font-sans">
      <header className="border-b border-ink-60/15 pb-6">
        <h1 className="font-serif text-3xl font-bold">ConceptDNA Design System (Phase 1.5)</h1>
        <p className="text-xs text-ink-60 mt-1">
          Component-driven, semantic tokenized design system for high-focus NEET preparation.
        </p>
      </header>

      {/* Buttons */}
      <section className="space-y-4">
        <h2 className="font-serif text-lg font-semibold">1. Button Variants & Sizes</h2>
        <div className="flex flex-wrap gap-3 items-center">
          <Button variant="primary">Primary Helix</Button>
          <Button variant="secondary">Secondary Paper</Button>
          <Button variant="outline">Outline</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="signal">Signal Action</Button>
          <Button variant="rank">AIR Rank Action</Button>
          <Button variant="danger">Danger</Button>
          <Button variant="primary" isLoading>Loading</Button>
        </div>
      </section>

      {/* Status Badges */}
      <section className="space-y-4">
        <h2 className="font-serif text-lg font-semibold">2. Status & Pipeline Badges</h2>
        <div className="flex flex-wrap gap-3 items-center">
          <PipelineStatusBadge status="validated" />
          <PipelineStatusBadge status="running" />
          <QuestionStatusBadge status="approved" />
          <QuestionStatusBadge status="pending_review" />
          <AttemptStatusBadge status="submitted" />
          <ConfidenceBadge score={0.94} />
          <ConfidenceBadge score={0.72} />
        </div>
      </section>

      {/* Form Controls */}
      <section className="space-y-4">
        <h2 className="font-serif text-lg font-semibold">3. Form Controls</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 p-6 rounded-xl border border-ink-60/15 bg-paper-card">
          <Input label="Student Name" placeholder="e.g. Manju Saini" />
          <Select
            label="Target Subject"
            options={[
              { label: "Physics", value: "Physics" },
              { label: "Chemistry", value: "Chemistry" },
              { label: "Botany", value: "Botany" },
              { label: "Zoology", value: "Zoology" },
            ]}
          />
          <div className="flex items-center gap-6 pt-2">
            <Checkbox label="Enable Autosave" defaultChecked />
            <Radio label="Desktop Mode" defaultChecked />
            <Switch checked={true} onChange={() => {}} label="Quiet Mode" />
          </div>
        </div>
      </section>

      {/* Question Palette Chips */}
      <section className="space-y-4">
        <h2 className="font-serif text-lg font-semibold">4. Question Palette Status Chips</h2>
        <div className="flex flex-wrap gap-2">
          <QuestionChip index={0} status="answered" />
          <QuestionChip index={1} status="answered" />
          <QuestionChip index={2} status="marked" />
          <QuestionChip index={3} status="unanswered" isCurrent />
          <QuestionChip index={4} status="correct" />
          <QuestionChip index={5} status="incorrect" />
        </div>
      </section>

      {/* Visualizations */}
      <section className="space-y-4">
        <h2 className="font-serif text-lg font-semibold">5. Helix Mastery Braid & Data Viz</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="p-6 rounded-xl border border-ink-60/15 bg-paper-card space-y-4">
            <HelixProgress
              label="Kinematics & Motion"
              accuracyMastery={85}
              speedMastery={70}
              confidence={1}
              questionsAttempted={30}
            />
            <HelixProgress
              label="Thermodynamics"
              accuracyMastery={62}
              speedMastery={35}
              confidence={0.4}
              questionsAttempted={3}
            />
          </div>

          <div className="p-6 rounded-xl border border-ink-60/15 bg-paper-card flex items-center justify-around">
            <ProgressRing value={88} label="Overall" sublabel="Accuracy" />
            <DonutChart
              data={[
                { label: "Correct", value: 32, color: "#3b82f6" },
                { label: "Incorrect", value: 8, color: "#d93838" },
                { label: "Unanswered", value: 5, color: "#6b6f80" },
              ]}
            />
          </div>
        </div>
      </section>
    </div>
  );
};
