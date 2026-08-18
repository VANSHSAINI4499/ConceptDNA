import React from "react";
import Link from "next/link";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import { Card } from "@/components/Card";
import ImagePlaceholder from "@/components/ImagePlaceholder";
import {
  TargetIcon,
  BrainIcon,
  BarChartIcon,
  TrendingUpIcon,
  LayersIcon,
  StarIcon,
  PlayIcon,
  LockIcon,
  ArrowRightIcon,
  CheckIcon,
  ShieldCheckIcon,
  UserIcon,
  RocketIcon,
  InstagramIcon,
  YoutubeIcon,
  SendIcon,
  TwitterIcon,
  DotGridIcon,
} from "@/components/Icons";

/* ---------- Shared logo mark ---------- */

const Logo: React.FC<{ light?: boolean }> = ({ light = true }) => (
  <span className="flex items-center gap-2">
    <DotGridIcon size={22} className="text-helix" />
    <span className={`font-serif text-base font-semibold ${light ? "text-white" : "text-ink"}`}>ConceptDNA</span>
  </span>
);

/* ---------- Nav ---------- */

const NAV_LINKS = [
  { href: "#why", label: "Why ConceptDNA?" },
  { href: "#why", label: "Features" },
  { href: "/demo", label: "Demo Test" },
  { href: "#how-it-works", label: "How It Works" },
  { href: "/onboarding/plans", label: "Pricing" },
  { href: "#faq", label: "FAQ" },
];

export const MarketingNav: React.FC = () => (
  <header className="chrome-scope sticky top-0 z-40 border-b border-ink-60/10 bg-paper/90 backdrop-blur-md">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
      <Link href="/">
        <Logo />
      </Link>
      <nav className="hidden lg:flex items-center gap-7 text-sm text-ink-60">
        {NAV_LINKS.map((link) => (
          <a key={link.label} href={link.href} className="hover:text-ink transition-colors whitespace-nowrap">
            {link.label}
          </a>
        ))}
      </nav>
      <div className="flex items-center gap-3">
        <Link href="/login" className="text-sm font-medium text-ink-60 hover:text-ink transition-colors hidden sm:inline-block">
          Login
        </Link>
        <Link href="/signup">
          <Button size="sm">Enroll Now</Button>
        </Link>
      </div>
    </div>
  </header>
);

/* ---------- Hero ---------- */

const HelixHeroVisual: React.FC = () => {
  const dots = React.useMemo(
    () =>
      Array.from({ length: 26 }).map((_, i) => {
        const t = i / 25;
        const y = 20 + t * 280;
        const amp = 95 * Math.sin(t * Math.PI); // taper at both ends, like a real helix silhouette
        const phase = t * Math.PI * 3.4;
        return {
          x1: 160 + Math.sin(phase) * amp,
          x2: 160 - Math.sin(phase) * amp,
          y,
        };
      }),
    []
  );

  return (
    <div className="relative">
      <div className="relative rounded-2xl bg-paper-muted p-6 overflow-hidden">
        <svg viewBox="0 0 320 320" className="w-full h-auto">
          <defs>
            <radialGradient id="heroGlow" cx="50%" cy="50%" r="60%">
              <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.25" />
              <stop offset="100%" stopColor="#3b82f6" stopOpacity="0" />
            </radialGradient>
          </defs>
          <circle cx="160" cy="160" r="150" fill="url(#heroGlow)" />
          {dots.map((d, i) => (
            <line key={`l1-${i}`} x1={d.x1} y1={d.y} x2={d.x2} y2={d.y} stroke="rgba(139,92,246,0.15)" strokeWidth="1" />
          ))}
          <polyline
            points={dots.map((d) => `${d.x1},${d.y}`).join(" ")}
            fill="none"
            stroke="#3b82f6"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <polyline
            points={dots.map((d) => `${d.x2},${d.y}`).join(" ")}
            fill="none"
            stroke="#8b5cf6"
            strokeWidth="2"
            strokeLinecap="round"
          />
          {dots.map((d, i) => (
            <React.Fragment key={`dots-${i}`}>
              <circle cx={d.x1} cy={d.y} r={i % 3 === 0 ? 3.2 : 1.6} fill="#60a5fa" />
              <circle cx={d.x2} cy={d.y} r={i % 4 === 0 ? 3 : 1.6} fill="#a78bfa" />
            </React.Fragment>
          ))}
        </svg>
      </div>

      {/* Floating feature callouts, one per corner */}
      <Card padding="sm" className="absolute -top-4 -left-6 hidden sm:flex items-start gap-2.5 animate-fade-in shadow-lg max-w-[168px]">
        <span className="h-7 w-7 rounded-md bg-helix/10 flex items-center justify-center text-helix shrink-0">
          <TargetIcon size={14} />
        </span>
        <span>
          <span className="block text-xs font-semibold text-ink">AI Adaptive Tests</span>
          <span className="block text-[10px] text-ink-60 leading-snug">Questions adapt to your performance</span>
        </span>
      </Card>
      <Card padding="sm" className="absolute top-8 -right-8 hidden sm:flex items-start gap-2.5 animate-fade-in shadow-lg max-w-[168px]">
        <span className="h-7 w-7 rounded-md bg-rank/10 flex items-center justify-center text-rank shrink-0">
          <UserIcon size={14} />
        </span>
        <span>
          <span className="block text-xs font-semibold text-ink">Deep Analysis</span>
          <span className="block text-[10px] text-ink-60 leading-snug">Know what to improve and where</span>
        </span>
      </Card>
      <Card padding="sm" className="absolute bottom-16 -left-8 hidden sm:flex items-start gap-2.5 animate-fade-in shadow-lg max-w-[168px]">
        <span className="h-7 w-7 rounded-md bg-signal/10 flex items-center justify-center text-signal shrink-0">
          <TargetIcon size={14} />
        </span>
        <span>
          <span className="block text-xs font-semibold text-ink">Smart Recommendations</span>
          <span className="block text-[10px] text-ink-60 leading-snug">Personalized practice and next steps</span>
        </span>
      </Card>
      <Card padding="sm" className="absolute -bottom-4 -right-4 hidden sm:flex items-start gap-2.5 animate-fade-in shadow-lg max-w-[168px]">
        <span className="h-7 w-7 rounded-md bg-helix/10 flex items-center justify-center text-helix shrink-0">
          <TrendingUpIcon size={14} />
        </span>
        <span>
          <span className="block text-xs font-semibold text-ink">Predict Your NEET Score</span>
          <span className="block text-[10px] text-ink-60 leading-snug">AI predicts your score based on trends</span>
        </span>
      </Card>
    </div>
  );
};

export const Hero: React.FC = () => (
  <section className="chrome-scope relative overflow-hidden bg-paper">
    <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-12 md:py-16 grid grid-cols-1 lg:grid-cols-2 gap-14 items-center">
      <div>
        <Badge tone="neutral" size="sm" className="mb-5 bg-white/10 text-white border-white/15">
          <PlayIcon size={11} /> AI-Powered NEET Preparation
        </Badge>
        <h1 className="font-serif text-4xl md:text-5xl font-bold leading-tight">
          <span className="text-white">Understand Better.</span>
          <br />
          <span className="text-helix">Prepare Smarter.</span>
        </h1>
        <p className="mt-5 text-base text-ink-60 max-w-lg leading-relaxed">
          ConceptDNA is your AI-driven learning intelligence platform that adapts to you, analyzes you, and
          helps you improve faster for NEET.
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-4">
          <Link href="/demo">
            <Button size="lg">Try Demo Test (20 Questions) →</Button>
          </Link>
          <Link href="/signup">
            <Button size="lg" variant="outline" className="border-white/25 text-white hover:bg-white/10">
              Enroll Now →
            </Button>
          </Link>
        </div>
        <div className="mt-9 flex flex-wrap items-center gap-6">
          <div className="flex items-center gap-3">
            <div className="flex -space-x-2">
              {[0, 1, 2].map((i) => (
                <ImagePlaceholder
                  key={i}
                  label=""
                  aspect="square"
                  rounded="full"
                  className="h-8 w-8 p-0 border-2 border-paper"
                />
              ))}
            </div>
            <span className="text-xs text-ink-60">
              Trusted by <strong className="text-white">50,000+ NEET Aspirants</strong>
              <br />across India
            </span>
          </div>
          <span className="hidden sm:block h-8 w-px bg-white/10" />
          <div className="flex items-center gap-2.5">
            <ShieldCheckIcon size={20} className="text-helix shrink-0" />
            <span className="text-xs text-ink-60">
              AI-Powered | Personalized | Reliable
              <br />Your Preparation. Our Intelligence.
            </span>
          </div>
        </div>
      </div>
      <HelixHeroVisual />
    </div>
  </section>
);

/* ---------- Why ContentDNA ---------- */

const FEATURES = [
  {
    icon: BrainIcon,
    tint: "bg-helix/10 text-helix",
    title: "AI Adaptive Tests",
    desc: "Every test adapts to your ability and gives the right level of questions.",
  },
  {
    icon: BarChartIcon,
    tint: "bg-emerald-500/10 text-emerald-600",
    title: "Deep Performance Analysis",
    desc: "Detailed insights into accuracy, time, mistakes, concepts and improvement areas.",
  },
  {
    icon: TargetIcon,
    tint: "bg-rank/10 text-rank",
    title: "Personalized Learning",
    desc: "Get topic-wise recommendations and practice based on your weakness and strengths.",
  },
  {
    icon: TrendingUpIcon,
    tint: "bg-signal/10 text-signal",
    title: "NEET Score Prediction",
    desc: "Predict your NEET score with advanced AI based on your preparation trend.",
  },
  {
    icon: LayersIcon,
    tint: "bg-helix/10 text-helix",
    title: "All in One Platform",
    desc: "Tests, Practice, Analysis, Study Material and more — everything in one place.",
  },
];

export const WhySection: React.FC = () => (
  <section id="why" className="py-14">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="text-center mb-12">
        <h2 className="font-serif text-3xl font-bold text-ink">Why ConceptDNA?</h2>
        <span className="inline-block w-10 h-1 rounded-full bg-helix mt-3" />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-5">
        {FEATURES.map((f) => (
          <Card key={f.title} variant="interactive" className="flex flex-col gap-3 bg-paper-muted border-none">
            <div className={`h-10 w-10 rounded-lg flex items-center justify-center ${f.tint}`}>
              <f.icon size={18} />
            </div>
            <h3 className="font-serif text-sm font-semibold text-ink">{f.title}</h3>
            <p className="text-xs text-ink-60 leading-relaxed">{f.desc}</p>
          </Card>
        ))}
      </div>
    </div>
  </section>
);

/* ---------- Demo Test Preview ---------- */

export const DemoPreview: React.FC = () => (
  <section className="py-14">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="chrome-scope bg-paper rounded-2xl p-6 md:p-10 grid grid-cols-1 lg:grid-cols-[1fr_1.1fr_0.9fr] gap-8">
        <div>
          <Badge tone="neutral" size="xs" className="mb-4 bg-white/10 text-white border-white/15">
            TRY BEFORE YOU ENROLL
          </Badge>
          <h2 className="font-serif text-2xl font-bold text-white leading-snug">
            Take a Demo Test
            <br />
            Absolutely <span className="text-helix">Free!</span>
          </h2>
          <ul className="mt-6 space-y-2.5">
            {["20 Questions", "Real AI-Powered Experience", "Instant Analysis", "See how ConceptDNA works for you"].map(
              (item) => (
                <li key={item} className="flex items-center gap-2.5 text-sm text-ink-60">
                  <CheckIcon size={14} className="text-emerald-400 shrink-0" />
                  {item}
                </li>
              )
            )}
          </ul>
          <Link href="/demo" className="block mt-6">
            <Button className="bg-white text-ink hover:bg-white/90" fullWidth>
              Start Demo Test (20 Questions) →
            </Button>
          </Link>
          <p className="mt-2.5 text-[11px] text-ink-60 text-center">No Sign Up Required</p>
        </div>

        <Card className="self-start">
          <div className="flex items-center justify-between mb-4">
            <Badge tone="neutral" size="xs" mono>Question 07 / 20</Badge>
            <div className="flex items-center gap-3 text-xs text-ink-60 font-mono">
              <span>Physics</span>
              <span>00:19:42</span>
            </div>
          </div>
          <p className="text-sm text-ink mb-4 leading-relaxed">
            A body of mass m is projected with velocity u at an angle θ with the horizontal. The maximum
            height reached by the projectile is:
          </p>
          <div className="space-y-2">
            {["u² sin²θ / 2g", "u² sin θ / g", "u² cos²θ / 2g", "u² sin²θ / g"].map((opt, i) => (
              <div
                key={opt}
                className="px-4 py-2.5 rounded-md border border-ink-60/15 text-sm text-ink-60 flex items-center gap-2"
              >
                <span className="font-mono font-semibold text-ink">{String.fromCharCode(65 + i)}</span>
                {opt}
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between mt-5">
            <Button variant="ghost" size="sm">← Previous</Button>
            <Button size="sm">Next →</Button>
          </div>
        </Card>

        <Card className="chrome-scope self-start bg-paper-muted">
          <h3 className="font-serif text-sm font-semibold text-white mb-5">Demo Analysis Preview</h3>
          <div className="flex flex-col items-center py-2">
            <div className="relative h-32 w-32 rounded-full border-[10px] border-white/10 flex items-center justify-center mb-2">
              <div className="absolute inset-0 rounded-full border-[10px] border-emerald-400 border-r-transparent border-b-transparent -rotate-45" />
              <div className="text-center">
                <div className="font-mono text-2xl font-bold text-white">16</div>
                <div className="text-[10px] text-ink-60">/20</div>
              </div>
            </div>
            <span className="text-xs font-medium text-emerald-400">Good Start!</span>
          </div>
          <div className="grid grid-cols-2 gap-3 mt-4 text-center">
            {[
              { label: "Accuracy", value: "80%" },
              { label: "Time / Q", value: "58 sec" },
              { label: "Correct", value: "16" },
              { label: "Incorrect", value: "4" },
            ].map((s) => (
              <div key={s.label}>
                <div className="font-mono text-sm font-bold text-white">{s.value}</div>
                <div className="text-[10px] text-ink-60">{s.label}</div>
              </div>
            ))}
          </div>
          <Link href="/signup" className="block mt-5">
            <Button fullWidth size="sm">View Full Analysis →</Button>
          </Link>
          <p className="mt-2.5 flex items-center justify-center gap-1.5 text-[11px] text-ink-60">
            <LockIcon size={10} /> Enroll to Unlock Deep Analysis
          </p>
        </Card>
      </div>
    </div>
  </section>
);

/* ---------- How It Works ---------- */

const STEPS = [
  { icon: BarChartIcon, title: "Take a Test", desc: "Attempt AI-powered tests that adapt to you." },
  { icon: BrainIcon, title: "AI Analyzes", desc: "Our AI analyzes your performance in depth." },
  { icon: TargetIcon, title: "Get Insights", desc: "Understand your strengths, weaknesses & mistakes." },
  { icon: TrendingUpIcon, title: "Practice Smart", desc: "Practice personalized topics recommended for you." },
  { icon: StarIcon, title: "Improve & Repeat", desc: "Improve continuously and achieve your NEET goal." },
];

export const HowItWorks: React.FC = () => (
  <section id="how-it-works" className="py-14">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="text-center mb-14">
        <h2 className="font-serif text-3xl font-bold text-ink">How ConceptDNA Works?</h2>
        <span className="inline-block w-10 h-1 rounded-full bg-helix mt-3" />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-5 gap-6 relative">
        <div className="hidden sm:block absolute top-7 left-[10%] right-[10%] h-px border-t-2 border-dashed border-ink-60/20" />
        {STEPS.map((s) => (
          <div key={s.title} className="relative flex flex-col items-center text-center gap-3">
            <div className="h-14 w-14 rounded-full bg-paper-card border border-ink-60/15 shadow-sm flex items-center justify-center text-helix z-10">
              <s.icon size={22} />
            </div>
            <h3 className="font-serif text-sm font-semibold text-ink">{s.title}</h3>
            <p className="text-xs text-ink-60 leading-relaxed">{s.desc}</p>
          </div>
        ))}
      </div>
    </div>
  </section>
);

/* ---------- Stats + Testimonial ---------- */

const STATS = [
  { icon: UserIcon, value: "50,000+", label: "Students" },
  { icon: LayersIcon, value: "10L+", label: "Tests Attempted" },
  { icon: TargetIcon, value: "98%", label: "Satisfaction" },
  { icon: BarChartIcon, value: "4.8/5", label: "Student Rating" },
];

export const StatsTestimonial: React.FC = () => (
  <section className="py-14">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 grid grid-cols-1 lg:grid-cols-[1fr_1.2fr] gap-8 items-stretch">
      <div className="chrome-scope bg-paper rounded-2xl p-8">
        <h3 className="font-serif text-lg font-semibold text-white mb-1">ConceptDNA in Numbers</h3>
        <span className="inline-block w-8 h-1 rounded-full bg-helix mb-6" />
        <div className="grid grid-cols-2 gap-6">
          {STATS.map((s) => (
            <div key={s.label} className="flex items-start gap-3">
              <span className="h-9 w-9 rounded-md bg-white/10 flex items-center justify-center text-helix shrink-0">
                <s.icon size={16} />
              </span>
              <span>
                <span className="block font-mono text-2xl font-bold text-white tabular-nums">{s.value}</span>
                <span className="block text-[11px] text-ink-60">{s.label}</span>
              </span>
            </div>
          ))}
        </div>
      </div>

      <Card className="flex flex-col sm:flex-row items-center gap-6 overflow-hidden" padding="lg">
        <div>
          <span className="text-3xl text-helix/40 font-serif leading-none">&ldquo;</span>
          <div className="flex gap-1 mb-3 text-signal">
            {Array.from({ length: 5 }).map((_, i) => (
              <StarIcon key={i} size={14} />
            ))}
          </div>
          <p className="text-base font-serif text-ink leading-relaxed">
            ConceptDNA doesn&apos;t just give tests, it understands me and shows me the right path.
          </p>
          <p className="mt-4 text-xs text-ink-60">— Ananya Singh, NEET Aspirant</p>
        </div>
        <ImagePlaceholder label="Student photo" aspect="portrait" rounded="lg" className="w-full sm:w-40 shrink-0" />
      </Card>
    </div>
  </section>
);

/* ---------- CTA Banner ---------- */

export const CtaBanner: React.FC = () => (
  <section className="py-4 pb-16">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <Card
        padding="md"
        className="flex flex-col sm:flex-row items-center justify-between gap-5 border-none text-center sm:text-left"
        style={{ background: "var(--gradient-brand)" }}
      >
        <div className="flex items-center gap-4">
          <span className="h-11 w-11 rounded-full bg-white/15 flex items-center justify-center text-white shrink-0">
            <RocketIcon size={20} />
          </span>
          <div>
            <h2 className="font-serif text-lg font-bold text-white">
              Ready to take your preparation to the next level?
            </h2>
            <p className="text-sm text-white/80 mt-0.5">
              Enroll now and unlock unlimited tests, deep AI analysis and personalized learning.
            </p>
          </div>
        </div>
        <Link href="/signup" className="shrink-0">
          <Button size="md" className="bg-white text-ink hover:bg-white/90" rightIcon={<ArrowRightIcon size={16} />}>
            Get Enrolled Now
          </Button>
        </Link>
      </Card>
    </div>
  </section>
);

/* ---------- Footer ---------- */

const FOOTER_COLUMNS: { title: string; links: string[] }[] = [
  { title: "Platform", links: ["Demo Test", "Features", "How It Works", "Pricing"] },
  { title: "Support", links: ["FAQ", "Contact Us", "Privacy Policy", "Terms & Conditions"] },
  { title: "Company", links: ["About Us", "Careers", "Blog", "Media Kit"] },
];

const SOCIAL_ICONS = [InstagramIcon, YoutubeIcon, SendIcon, TwitterIcon];

export const MarketingFooter: React.FC = () => (
  <footer className="chrome-scope bg-paper py-14">
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="grid grid-cols-2 md:grid-cols-5 gap-10">
        <div className="col-span-2">
          <Logo />
          <p className="text-xs text-ink-60 max-w-xs leading-relaxed mt-3">
            AI-Powered Learning Intelligence Platform for NEET Aspirants.
          </p>
          <div className="flex gap-3 mt-5">
            {SOCIAL_ICONS.map((Icon, i) => (
              <span
                key={i}
                className="h-8 w-8 rounded-full border border-white/15 flex items-center justify-center text-ink-60 hover:text-white hover:border-white/30 transition-colors"
              >
                <Icon size={14} />
              </span>
            ))}
          </div>
        </div>
        {FOOTER_COLUMNS.map((col) => (
          <div key={col.title}>
            <h4 className="text-xs font-semibold text-white mb-3">{col.title}</h4>
            <ul className="space-y-2">
              {col.links.map((link) => (
                <li key={link}>
                  <a href="#" className="text-xs text-ink-60 hover:text-white transition-colors">
                    {link}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
        <div>
          <h4 className="text-xs font-semibold text-white mb-3">Download App</h4>
          <div className="flex flex-col gap-2.5">
            <ImagePlaceholder label="Google Play badge" aspect="wide" rounded="md" className="h-9 w-32 p-0" />
            <ImagePlaceholder label="App Store badge" aspect="wide" rounded="md" className="h-9 w-32 p-0" />
          </div>
        </div>
      </div>
      <div className="mt-12 pt-6 border-t border-white/10 text-center">
        <span className="text-[11px] text-ink-60">© {new Date().getFullYear()} ConceptDNA. All rights reserved.</span>
      </div>
    </div>
  </footer>
);
