"use client";

import { useEffect, useRef, useState } from "react";
import { verifyPhone, type ProfileResponse } from "@/lib/api";

// Single source of truth for OTP length — the MSG91 widget dashboard is
// configured for 6-digit OTPs (Widget Type: OTP, Contact Point: Mobile
// Number). If that widget config ever changes, update this one constant.
const OTP_LENGTH = 6;
const RESEND_SECONDS = 30;
const WIDGET_SCRIPT_URLS = ["https://verify.msg91.com/otp-provider.js", "https://verify.phone91.com/otp-provider.js"];

type Stage = "phone" | "sending" | "otp" | "verifying" | "verified" | "error";

interface Msg91SuccessData {
  message: string; // MSG91 widget access-token
  [key: string]: unknown;
}

declare global {
  interface Window {
    initSendOTP?: (config: Record<string, unknown>) => void;
    sendOtp?: (
      identifier: string,
      onSuccess?: (data: Msg91SuccessData) => void,
      onFailure?: (error: unknown) => void,
    ) => void;
    retryOtp?: (
      channel: string | null,
      onSuccess?: (data: Msg91SuccessData) => void,
      onFailure?: (error: unknown) => void,
    ) => void;
    verifyOtp?: (
      otp: string,
      onSuccess?: (data: Msg91SuccessData) => void,
      onFailure?: (error: unknown) => void,
    ) => void;
  }
}

// Normalizes to the same +91XXXXXXXXXX shape the backend expects
// (app/services/phone.py) — client-side convenience only, the server
// re-validates independently.
function normalizePhone(raw: string): string | null {
  const digits = raw.replace(/\D/g, "");
  const withCountry = digits.length === 10 ? `91${digits}` : digits;
  return /^91\d{10}$/.test(withCountry) ? `+${withCountry}` : null;
}

export default function PhoneOtpWidget({
  accessToken,
  onVerified,
}: {
  accessToken: string;
  onVerified: (profile: ProfileResponse) => void;
}) {
  const [stage, setStage] = useState<Stage>("phone");
  const [rawPhone, setRawPhone] = useState("");
  const [digits, setDigits] = useState<string[]>(Array(OTP_LENGTH).fill(""));
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [widgetReady, setWidgetReady] = useState(false);
  const inputsRef = useRef<(HTMLInputElement | null)[]>([]);
  const phoneRef = useRef<string>("");

  useEffect(() => {
    const widgetId = process.env.NEXT_PUBLIC_MSG91_WIDGET_ID;
    const tokenAuth = process.env.NEXT_PUBLIC_MSG91_WIDGET_TOKEN;
    if (!widgetId || !tokenAuth) {
      setError("Phone verification is not configured yet.");
      return;
    }

    const configuration = {
      widgetId,
      tokenAuth,
      exposeMethods: true,
      success: (data: Msg91SuccessData) => {
        void handleWidgetSuccess(data);
      },
      failure: () => {
        setError("Could not verify this code. Please try again.");
        setStage("otp");
      },
    };

    let cancelled = false;

    // MSG91's script defines window.initSendOTP only once it has actually
    // loaded — calling it any earlier is a silent no-op (this was the bug:
    // initSendOTP was previously called before the script tag was even
    // appended, so window.sendOtp/retryOtp/verifyOtp never got created).
    function initializeWidget() {
      console.log("[MSG91] script loaded");
      if (cancelled) return;
      if (typeof window.initSendOTP !== "function") {
        console.log("[MSG91] initSendOTP not found on window after script load");
        setError("Phone verification could not be initialized.");
        return;
      }
      window.initSendOTP(configuration);
      console.log("[MSG91] initSendOTP called");
      console.log(
        "[MSG91] typeof sendOtp/retryOtp/verifyOtp immediately after init (expected undefined — widget bootstraps async):",
        typeof window.sendOtp,
        typeof window.retryOtp,
        typeof window.verifyOtp,
      );

      // MSG91's widget is an Angular custom element that does its own
      // network round-trip before exposing window.sendOtp/retryOtp/
      // verifyOtp — there's no synchronous "ready" callback for this, so
      // poll rather than checking once right after initSendOTP() returns
      // (which is what the earlier version incorrectly did).
      const POLL_INTERVAL_MS = 250;
      const POLL_TIMEOUT_MS = 10000;
      const startedAt = Date.now();
      function pollForReady() {
        if (cancelled) return;
        if (typeof window.sendOtp === "function") {
          console.log("[MSG91] widget initialization success (sendOtp appeared after", Date.now() - startedAt, "ms)");
          setWidgetReady(true);
          return;
        }
        if (Date.now() - startedAt >= POLL_TIMEOUT_MS) {
          console.log("[MSG91] widget initialization failed: sendOtp not exposed within", POLL_TIMEOUT_MS, "ms");
          setError("Phone verification could not be initialized. Please refresh and try again.");
          return;
        }
        setTimeout(pollForReady, POLL_INTERVAL_MS);
      }
      pollForReady();
    }

    function load(urls: string[], i = 0) {
      if (cancelled || i >= urls.length) return;
      const script = document.createElement("script");
      script.src = urls[i];
      script.async = true;
      script.onload = initializeWidget;
      script.onerror = () => load(urls, i + 1);
      document.head.appendChild(script);
    }
    load(WIDGET_SCRIPT_URLS);

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const t = setTimeout(() => setSecondsLeft((s) => s - 1), 1000);
    return () => clearTimeout(t);
  }, [secondsLeft]);

  async function handleWidgetSuccess(data: Msg91SuccessData) {
    setStage("verifying");
    setError(null);
    try {
      const profile = await verifyPhone(accessToken, phoneRef.current, data.message);
      setStage("verified");
      onVerified(profile);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification could not be completed.");
      setStage("otp");
    }
  }

  function handleSendOtp(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const normalized = normalizePhone(rawPhone);
    if (!normalized) {
      setError("Enter a valid 10-digit mobile number.");
      return;
    }
    if (!widgetReady || typeof window.sendOtp !== "function") {
      setError("Phone verification is still loading. Please try again in a moment.");
      return;
    }
    phoneRef.current = normalized;
    setStage("sending");
    // MSG91's custom Web SDK expects the identifier WITHOUT a leading "+"
    // (e.g. "919876543210", not "+919876543210") — normalized (E.164, with
    // "+") is kept in phoneRef for our own backend call in
    // handleWidgetSuccess, which does expect E.164.
    window.sendOtp(
      normalized.replace(/^\+/, ""),
      () => {
        setStage("otp");
        setSecondsLeft(RESEND_SECONDS);
      },
      () => {
        setError("Could not send the code. Please try again.");
        setStage("phone");
      },
    );
  }

  function handleResend() {
    if (secondsLeft > 0 || typeof window.retryOtp !== "function") return;
    setError(null);
    window.retryOtp(
      null,
      () => setSecondsLeft(RESEND_SECONDS),
      () => setError("Could not resend the code. Please try again."),
    );
  }

  function handleDigitChange(index: number, value: string) {
    if (!/^\d*$/.test(value)) return;
    const next = [...digits];
    next[index] = value.slice(-1);
    setDigits(next);
    if (value && index < OTP_LENGTH - 1) inputsRef.current[index + 1]?.focus();

    const code = next.join("");
    if (code.length === OTP_LENGTH && typeof window.verifyOtp === "function") {
      setStage("verifying");
      setError(null);
      window.verifyOtp(code, undefined, () => {
        setError("Invalid OTP. Please try again.");
        setStage("otp");
        setDigits(Array(OTP_LENGTH).fill(""));
        inputsRef.current[0]?.focus();
      });
    }
  }

  function handleDigitKeyDown(index: number, e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Backspace" && !digits[index] && index > 0) inputsRef.current[index - 1]?.focus();
  }

  if (stage === "phone" || stage === "sending") {
    return (
      <form onSubmit={handleSendOtp} className="space-y-4">
        <label className="block">
          <span className="text-sm text-[#6b6f80]">Mobile number</span>
          <div className="mt-1 flex items-center rounded-md border border-[#14182b]/15 bg-white focus-within:border-[#3b82f6] focus-within:ring-2 focus-within:ring-[#3b82f6]/20 transition-shadow">
            <span className="pl-3 text-sm text-[#6b6f80]">+91</span>
            <input
              required
              type="tel"
              inputMode="numeric"
              maxLength={10}
              value={rawPhone}
              onChange={(e) => setRawPhone(e.target.value.replace(/\D/g, ""))}
              placeholder="98765 43210"
              className="w-full rounded-md bg-transparent px-2 py-2.5 text-sm text-[#14182b] outline-none"
            />
          </div>
        </label>

        {error && <p className="text-sm text-red-600">{error}</p>}

        <button
          type="submit"
          disabled={stage === "sending" || !widgetReady}
          className="w-full rounded-md py-2.5 text-sm font-medium text-white bg-[#3b82f6] hover:bg-[#2563eb] disabled:opacity-60 transition-colors"
        >
          {stage === "sending" ? "Sending OTP…" : widgetReady ? "Send OTP" : "Loading verification service…"}
        </button>
      </form>
    );
  }

  if (stage === "otp" || stage === "verifying") {
    return (
      <div className="space-y-4">
        <p className="text-sm text-[#6b6f80]">
          Enter the OTP sent to <span className="font-medium text-[#14182b]">+91 {rawPhone}</span>
        </p>

        <div className="flex gap-2.5">
          {digits.map((d, i) => (
            <input
              key={i}
              ref={(el) => {
                inputsRef.current[i] = el;
              }}
              value={d}
              disabled={stage === "verifying"}
              onChange={(e) => handleDigitChange(i, e.target.value)}
              onKeyDown={(e) => handleDigitKeyDown(i, e)}
              inputMode="numeric"
              maxLength={1}
              className="h-12 w-full rounded-md border border-[#14182b]/15 bg-white text-center text-lg font-mono font-semibold text-[#14182b] outline-none focus:border-[#3b82f6] focus:ring-2 focus:ring-[#3b82f6]/20 disabled:opacity-60"
            />
          ))}
        </div>

        {stage === "verifying" && <p className="text-sm text-[#6b6f80]">Verifying…</p>}
        {error && <p className="text-sm text-red-600">{error}</p>}

        <p className="text-sm text-[#6b6f80]">
          {secondsLeft > 0 ? (
            <>
              Resend code in <span className="font-mono">0:{secondsLeft.toString().padStart(2, "0")}</span>
            </>
          ) : (
            <button type="button" className="text-[#3b82f6] font-medium" onClick={handleResend}>
              Resend OTP
            </button>
          )}
        </p>
      </div>
    );
  }

  // stage === "verified"
  return <p className="text-sm font-medium text-green-700">Phone number verified.</p>;
}
