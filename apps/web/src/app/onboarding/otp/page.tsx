"use client";

import { useEffect, useRef, useState } from "react";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";

const CODE_LENGTH = 6;
const RESEND_SECONDS = 30;

export default function VerifyOtpPage() {
  const [digits, setDigits] = useState<string[]>(Array(CODE_LENGTH).fill(""));
  const [secondsLeft, setSecondsLeft] = useState(RESEND_SECONDS);
  const inputsRef = useRef<(HTMLInputElement | null)[]>([]);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const t = setTimeout(() => setSecondsLeft((s) => s - 1), 1000);
    return () => clearTimeout(t);
  }, [secondsLeft]);

  function handleChange(index: number, value: string) {
    if (!/^\d*$/.test(value)) return;
    const next = [...digits];
    next[index] = value.slice(-1);
    setDigits(next);
    if (value && index < CODE_LENGTH - 1) {
      inputsRef.current[index + 1]?.focus();
    }
  }

  function handleKeyDown(index: number, e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Backspace" && !digits[index] && index > 0) {
      inputsRef.current[index - 1]?.focus();
    }
  }

  const code = digits.join("");

  return (
    <AuthSplitLayout
      eyebrow="One more step"
      title="Verify your number"
      description="Enter the 6-digit code we sent via SMS."
    >
      <div className="flex gap-2.5">
        {digits.map((d, i) => (
          <input
            key={i}
            ref={(el) => {
              inputsRef.current[i] = el;
            }}
            value={d}
            onChange={(e) => handleChange(i, e.target.value)}
            onKeyDown={(e) => handleKeyDown(i, e)}
            inputMode="numeric"
            maxLength={1}
            className="h-12 w-full rounded-md border border-[#14182b]/15 bg-white text-center text-lg font-mono font-semibold text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20"
          />
        ))}
      </div>

      <button
        type="button"
        disabled={code.length !== CODE_LENGTH}
        className="mt-6 w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-40 transition-colors"
      >
        Verify &amp; Continue
      </button>

      <p className="mt-6 text-sm text-[#6b6f80]">
        {secondsLeft > 0 ? (
          <>Resend code in <span className="font-mono">0:{secondsLeft.toString().padStart(2, "0")}</span></>
        ) : (
          <button type="button" className="text-[#3b82f6] font-medium" onClick={() => setSecondsLeft(RESEND_SECONDS)}>
            Resend code
          </button>
        )}
      </p>
    </AuthSplitLayout>
  );
}
