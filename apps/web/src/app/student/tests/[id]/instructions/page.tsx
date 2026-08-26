import Link from "next/link";
import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getTest } from "@/lib/api";
import PageContainer from "@/components/student/PageContainer";
import StudentHeader from "@/components/student/StudentHeader";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import { ClockIcon, TargetIcon, FlagIcon, AlertTriangleIcon } from "@/components/Icons";
import type { TestType } from "@conceptdna/shared-types";

const CONTENT: Record<Exclude<TestType, "practice">, {
  title: string;
  subtitle: string;
  points: { icon: React.ReactNode; heading: string; body: string }[];
  cta: string;
}> = {
  diagnostic: {
    title: "Before you begin: Diagnostic Assessment",
    subtitle: "This is the first thing every student takes on ConceptDNA — it's how the system learns where you stand.",
    points: [
      {
        icon: <TargetIcon size={18} />,
        heading: "40 questions, 4 subjects",
        body: "10 questions each from Physics, Chemistry, Botany, and Zoology, covering a broad spread of topics rather than depth in any one.",
      },
      {
        icon: <FlagIcon size={18} />,
        heading: "Standard NEET marking",
        body: "+4 for a correct answer, −1 for a wrong one, 0 for unattempted — the same scheme used everywhere else in ConceptDNA.",
      },
      {
        icon: <AlertTriangleIcon size={18} />,
        heading: "Answer honestly, not strategically",
        body: "This result seeds your Learning DNA and every recovery recommendation after it. Guessing to inflate the score gives the system a worse starting picture than an honest attempt with visible gaps.",
      },
      {
        icon: <ClockIcon size={18} />,
        heading: "No pausing",
        body: "Once you begin, the timer runs until you submit. Refreshing the page resumes your answers, but there's no save-for-later.",
      },
    ],
    cta: "Begin Diagnostic",
  },
  mock: {
    title: "Before you begin: Full NEET Mock Examination",
    subtitle: "A full-length simulation of the real exam — treat it exactly like exam day.",
    points: [
      {
        icon: <TargetIcon size={18} />,
        heading: "180 questions, 720 marks",
        body: "45 questions each from Physics, Chemistry, Botany, and Zoology, matching the structure of the real NEET paper.",
      },
      {
        icon: <ClockIcon size={18} />,
        heading: "200 minutes",
        body: "The same duration as the actual exam. The timer starts the moment you click Begin and keeps running even if you navigate away or refresh.",
      },
      {
        icon: <FlagIcon size={18} />,
        heading: "Standard NEET marking",
        body: "+4 for a correct answer, −1 for a wrong one, 0 for unattempted.",
      },
      {
        icon: <AlertTriangleIcon size={18} />,
        heading: "One sitting, no pausing",
        body: "Clear 200 minutes before you start. There's no pause or save-and-resume — attempt it the way you'll sit the real exam.",
      },
    ],
    cta: "Begin Mock Examination",
  },
  milestone: {
    title: "Before you begin: Official Milestone Test",
    subtitle: "A full-length, sequential checkpoint — clearing it unlocks the next milestone in your progression.",
    points: [
      {
        icon: <TargetIcon size={18} />,
        heading: "180 questions, 720 marks",
        body: "45 questions each from Physics, Chemistry, Botany, and Zoology, matching the structure of the real NEET paper.",
      },
      {
        icon: <FlagIcon size={18} />,
        heading: "Standard NEET marking",
        body: "+4 for a correct answer, −1 for a wrong one, 0 for unattempted.",
      },
      {
        icon: <AlertTriangleIcon size={18} />,
        heading: "500+ to clear it",
        body: "Score 500 or higher to unlock the next milestone. A lower score doesn't lock you out — you can keep practicing and retry this milestone.",
      },
      {
        icon: <ClockIcon size={18} />,
        heading: "One sitting, no pausing",
        body: "The timer runs until you submit. There's no pause or save-and-resume.",
      },
    ],
    cta: "Begin Milestone Test",
  },
};

export default async function TestInstructionsPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const { accessToken } = await requireStudent();
  const test = await getTest(accessToken, id);

  if (test.status === "submitted") {
    redirect(`/student/tests/${id}/result`);
  }

  // Practice already gets a dedicated configuration screen before test
  // creation (/student/practice) — a second instructions interstitial here
  // would just repeat it, so go straight to the player.
  if (test.test_type === "practice") {
    redirect(`/student/tests/${id}`);
  }

  const content = CONTENT[test.test_type];

  return (
    <PageContainer maxWidth="md">
      <StudentHeader title={content.title} subtitle={content.subtitle} />

      <Card>
        <div className="space-y-5">
          {content.points.map((p) => (
            <div key={p.heading} className="flex items-start gap-4">
              <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-helix/10 text-helix">
                {p.icon}
              </div>
              <div>
                <h3 className="text-sm font-semibold text-ink">{p.heading}</h3>
                <p className="mt-0.5 text-sm text-ink-60 leading-relaxed">{p.body}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-8 flex items-center justify-between border-t border-ink-60/10 pt-5">
          <Link href="/student/tests" className="text-sm text-ink-60 underline">
            Cancel
          </Link>
          <Link href={`/student/tests/${id}`}>
            <Button size="md">{content.cta} →</Button>
          </Link>
        </div>
      </Card>
    </PageContainer>
  );
}
