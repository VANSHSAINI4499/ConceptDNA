import React from "react";
import Link from "next/link";
import { DnaIcon, SparklesIcon, ShieldCheckIcon } from "@/components/Icons";

export interface AuthSplitLayoutProps {
  eyebrow?: string;
  title: string;
  description: string;
  children: React.ReactNode;
}

const PANEL_POINTS = [
  { icon: DnaIcon, text: "Your own Learning DNA profile, not a generic score." },
  { icon: SparklesIcon, text: "AI-diagnosed weak topics, not guesswork." },
  { icon: ShieldCheckIcon, text: "Verified-safe for students under 18." },
];

/** Split-screen auth shell — dark branded left panel, white form surface on the right, per plan. */
export const AuthSplitLayout: React.FC<AuthSplitLayoutProps> = ({ eyebrow, title, description, children }) => (
  <div className="min-h-screen flex">
    <div
      className="hidden lg:flex lg:w-[42%] flex-col justify-between p-12 relative overflow-hidden"
      style={{ background: "var(--gradient-brand)" }}
    >
      <Link href="/" className="flex items-center gap-2 relative z-10">
        <span className="h-8 w-8 rounded-md bg-white/15 flex items-center justify-center text-white text-sm font-bold">
          C
        </span>
        <span className="font-serif text-lg font-semibold text-white">ConceptDNA</span>
      </Link>

      <div className="relative z-10">
        <h2 className="font-serif text-3xl font-bold text-white leading-tight max-w-sm">
          Performance intelligence built only for NEET aspirants.
        </h2>
        <ul className="mt-8 space-y-4">
          {PANEL_POINTS.map((p) => (
            <li key={p.text} className="flex items-center gap-3">
              <span className="h-8 w-8 rounded-full bg-white/15 flex items-center justify-center text-white shrink-0">
                <p.icon size={16} />
              </span>
              <span className="text-sm text-white/90">{p.text}</span>
            </li>
          ))}
        </ul>
      </div>

      <p className="relative z-10 text-xs text-white/60">© {new Date().getFullYear()} ConceptDNA</p>

      <div className="pointer-events-none absolute -bottom-24 -right-24 h-72 w-72 rounded-full bg-white/10 blur-3xl" />
    </div>

    <div className="flex-1 flex items-center justify-center p-6 sm:p-12 bg-form-surface">
      <div className="w-full max-w-sm">
        <Link href="/" className="lg:hidden flex items-center gap-2 mb-8">
          <span
            className="h-7 w-7 rounded-md flex items-center justify-center text-white text-xs font-bold"
            style={{ background: "var(--gradient-brand)" }}
          >
            C
          </span>
          <span className="font-serif text-base font-semibold text-[#14182b]">ConceptDNA</span>
        </Link>
        {eyebrow && <span className="text-xs font-semibold text-[#3b82f6] uppercase tracking-wide">{eyebrow}</span>}
        <h1 className="font-serif text-2xl font-bold text-[#14182b] mt-1">{title}</h1>
        <p className="mt-1.5 text-sm text-[#6b6f80]">{description}</p>
        <div className="mt-8">{children}</div>
      </div>
    </div>
  </div>
);

export default AuthSplitLayout;
