"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import type { MistakeItem } from "@conceptdna/shared-types";
import { Card } from "@/components/Card";
import Badge from "@/components/Badge";
import Tabs from "@/components/Tabs";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";
import SolutionContent from "@/components/content/SolutionContent";
import FinalAnswer from "@/components/content/FinalAnswer";

interface MistakeBookClientProps {
  items: MistakeItem[];
}

const ALL_SUBJECTS = "all";

export default function MistakeBookClient({ items }: MistakeBookClientProps) {
  const subjects = useMemo(() => {
    const seen = new Set<string>();
    for (const item of items) seen.add(item.subject);
    return Array.from(seen).sort();
  }, [items]);

  const [activeSubject, setActiveSubject] = useState<string>(ALL_SUBJECTS);

  const filteredItems = useMemo(() => {
    if (activeSubject === ALL_SUBJECTS) return items;
    return items.filter((item) => item.subject === activeSubject);
  }, [items, activeSubject]);

  const tabs = [
    { id: ALL_SUBJECTS, label: "All Subjects", count: items.length },
    ...subjects.map((subject) => ({
      id: subject,
      label: subject,
      count: items.filter((item) => item.subject === subject).length,
    })),
  ];

  return (
    <div className="space-y-6">
      <div className="bg-paper border border-ink-60/20 rounded-lg p-1.5 shadow-2xs overflow-x-auto">
        <Tabs tabs={tabs} activeTab={activeSubject} onChange={setActiveSubject} />
      </div>

      <div className="space-y-5">
        {filteredItems.map((item) => (
          <MistakeCard key={item.question_id} item={item} />
        ))}
      </div>
    </div>
  );
}

function MistakeCard({ item }: { item: MistakeItem }) {
  return (
    <Card className="p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-2 flex-wrap">
          <Badge tone="helix">{item.subject}</Badge>
          {item.chapter && <Badge tone="neutral">{item.chapter}</Badge>}
          {item.difficulty && <Badge tone="rank" className="capitalize">{item.difficulty}</Badge>}
        </div>
        <div className="flex items-center gap-2">
          {item.times_wrong > 1 && (
            <Badge tone="signal">Missed {item.times_wrong}×</Badge>
          )}
          <Link
            href={`/student/tests/${item.test_id}/solutions`}
            className="text-xs font-mono text-helix hover:underline"
          >
            View in Solutions →
          </Link>
        </div>
      </div>

      {item.stem_text && (
        <QuestionContent
          text={item.stem_text}
          className="block text-sm text-ink leading-relaxed whitespace-pre-line break-words mb-4"
        />
      )}

      {item.image_url && (
        <div className="relative w-full aspect-[16/10] max-h-[320px] rounded border border-ink-60/20 bg-paper/60 overflow-hidden flex items-center justify-center p-2 mb-4">
          <Image src={item.image_url} alt="Question diagram" fill className="object-contain" unoptimized />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg border border-signal/30 bg-signal/5 px-4 py-3">
          <span className="block text-[11px] font-mono font-semibold uppercase tracking-wide text-signal mb-1">
            Your Answer
          </span>
          <div className="flex items-start gap-2 text-sm text-ink">
            {item.selected_option_label && (
              <span className="font-mono text-ink-60">({item.selected_option_label})</span>
            )}
            {item.selected_option_content ? (
              <OptionContent text={item.selected_option_content} />
            ) : (
              <span className="text-ink-60">Not answered</span>
            )}
          </div>
        </div>
        {item.correct_option_content && (
          <FinalAnswer label={item.correct_option_label} content={item.correct_option_content} />
        )}
      </div>

      {item.explanation && (
        <div className="rounded-lg border border-ink-60/20 bg-paper p-4">
          <span className="block font-serif text-xs font-semibold text-ink mb-2">Explanation</span>
          <SolutionContent text={item.explanation} />
        </div>
      )}
    </Card>
  );
}
