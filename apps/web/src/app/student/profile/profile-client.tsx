"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { ProfileResponse } from "@/lib/api";
import { updatePreferences, changePhone, ApiError } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";

interface ProfileClientProps {
  profile: ProfileResponse;
  accessToken: string;
}

function formatDate(dateStr?: string | null): string {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-US", {
      month: "long",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return dateStr;
  }
}

export default function ProfileClient({ profile, accessToken }: ProfileClientProps) {
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState<boolean>(false);
  const [targetYear, setTargetYear] = useState<string>(String(profile.target_exam_year ?? 2026));
  const [paperTheme, setPaperTheme] = useState<"standard" | "high-contrast">(
    profile.theme_preference ?? "standard",
  );
  const [fontSize, setFontSize] = useState<"standard" | "large">(profile.font_size_preference ?? "standard");
  const [savedSuccess, setSavedSuccess] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [editingPhone, setEditingPhone] = useState(false);
  const [newPhone, setNewPhone] = useState("");
  const [phoneSaving, setPhoneSaving] = useState(false);
  const [phoneError, setPhoneError] = useState<string | null>(null);

  async function handleSignOut() {
    setLoggingOut(true);
    try {
      const supabase = createClient();
      await supabase.auth.signOut();
      router.push("/login");
    } catch {
      setLoggingOut(false);
    }
  }

  async function handleSavePreferences() {
    setSaving(true);
    setSaveError(null);
    try {
      await updatePreferences(accessToken, {
        target_exam_year: Number(targetYear),
        theme_preference: paperTheme,
        font_size_preference: fontSize,
      });
      setSavedSuccess(true);
      router.refresh();
      setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : "Could not save preferences. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  async function handleChangePhone() {
    setPhoneError(null);
    const digits = newPhone.replace(/\D/g, "");
    if (digits.length !== 10) {
      setPhoneError("Enter a valid 10-digit mobile number.");
      return;
    }
    setPhoneSaving(true);
    try {
      // Server clears phone_verified immediately on this call — the student
      // is then routed to re-verify the new number before anything trusts it.
      await changePhone(accessToken, digits);
      router.push("/verify-phone");
    } catch (err) {
      setPhoneError(err instanceof ApiError ? err.message : "Could not update phone number. Please try again.");
      setPhoneSaving(false);
    }
  }

  const isMinor = profile.is_minor ?? false;
  const consentStatus = profile.consent_status ?? (isMinor ? "pending" : "not_applicable");

  return (
    <div className="space-y-6">
      {/* 1. Account Identity Details */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Account Information</CardTitle>
              <CardDescription>Verified student credentials and account identity.</CardDescription>
            </div>
            <Badge tone="helix">STUDENT</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4 text-sm divide-y divide-ink-60/10">
          <div className="flex items-center justify-between pt-1">
            <span className="text-ink-60">Full Name</span>
            <span className="font-medium text-ink">{profile.full_name || "—"}</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Email Address</span>
            <span className="font-mono text-ink text-xs">{profile.email}</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Student ID</span>
            <span className="font-mono text-xs text-ink-60">{profile.id}</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Member Since</span>
            <span className="font-mono text-xs text-ink">{formatDate(profile.created_at)}</span>
          </div>
        </CardContent>
      </Card>

      {/* 1b. Phone Verification (MSG91 OTP) */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Phone Verification</CardTitle>
              <CardDescription>Used to secure your account and send important updates.</CardDescription>
            </div>
            <Badge tone={profile.phone_verified ? "helix" : "signal"}>
              {profile.phone_verified ? "Verified" : "Not Verified"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-ink-60">Mobile Number</span>
            <span className="font-mono text-ink">{profile.phone || "—"}</span>
          </div>

          {editingPhone ? (
            <div className="flex flex-col sm:flex-row sm:items-center gap-2 pt-2 border-t border-ink-60/10">
              <div className="flex items-center rounded-md border border-ink-60/20 bg-paper-card px-3 py-2 flex-1">
                <span className="text-xs text-ink-60 mr-1">+91</span>
                <input
                  type="tel"
                  inputMode="numeric"
                  maxLength={10}
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value.replace(/\D/g, ""))}
                  placeholder="98765 43210"
                  className="bg-transparent text-sm text-ink outline-none w-full"
                />
              </div>
              <div className="flex gap-2">
                <Button size="sm" onClick={handleChangePhone} disabled={phoneSaving}>
                  {phoneSaving ? "Saving…" : "Save & Verify"}
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setEditingPhone(false);
                    setPhoneError(null);
                  }}
                  disabled={phoneSaving}
                >
                  Cancel
                </Button>
              </div>
            </div>
          ) : (
            <Button size="sm" variant="secondary" onClick={() => setEditingPhone(true)}>
              {profile.phone ? "Change Phone Number" : "Add Phone Number"}
            </Button>
          )}

          {phoneError && <p className="text-xs text-signal">{phoneError}</p>}
          {editingPhone && (
            <p className="text-xs text-ink-60">
              Changing your number clears verification immediately — you&apos;ll need to verify the new number
              before continuing.
            </p>
          )}
        </CardContent>
      </Card>

      {/* 2. Target Exam & Interface Preferences */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Exam Target & Preferences</CardTitle>
              <CardDescription>Configure target exam year, paper background theme, and font sizing.</CardDescription>
            </div>
            {savedSuccess && <Badge tone="helix">✓ Preferences Saved</Badge>}
          </div>
        </CardHeader>
        <CardContent className="space-y-5 text-sm">
          {/* Target Year Selection */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1">
            <div>
              <div className="font-medium text-ink">Target NEET Exam Year</div>
              <div className="text-xs text-ink-60">Sets your exam target timeline for analytics and AIR scaling.</div>
            </div>
            <div className="flex gap-2">
              {["2026", "2027", "2028"].map((year) => (
                <button
                  key={year}
                  type="button"
                  onClick={() => setTargetYear(year)}
                  className={`px-3 py-1.5 text-xs font-mono rounded border transition-colors ${
                    targetYear === year
                      ? "bg-helix text-paper border-helix font-semibold"
                      : "bg-paper-card text-ink-60 border-ink-60/20 hover:text-ink"
                  }`}
                >
                  NEET {year}
                </button>
              ))}
            </div>
          </div>

          <div className="border-t border-ink-60/10 pt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <div className="font-medium text-ink">Exam Paper Background Theme</div>
              <div className="text-xs text-ink-60">The softer standard background reduces eye strain during long tests.</div>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setPaperTheme("standard")}
                className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                  paperTheme === "standard"
                    ? "bg-ink text-paper border-ink font-medium"
                    : "bg-paper-card text-ink-60 border-ink-60/20 hover:text-ink"
                }`}
              >
                Standard Paper
              </button>
              <button
                type="button"
                onClick={() => setPaperTheme("high-contrast")}
                className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                  paperTheme === "high-contrast"
                    ? "bg-ink text-paper border-ink font-medium"
                    : "bg-paper-card text-ink-60 border-ink-60/20 hover:text-ink"
                }`}
              >
                High Contrast White
              </button>
            </div>
          </div>

          <div className="border-t border-ink-60/10 pt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <div className="font-medium text-ink">Exam Text Font Sizing</div>
              <div className="text-xs text-ink-60">Adjust question stem typography size in the exam player.</div>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setFontSize("standard")}
                className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                  fontSize === "standard"
                    ? "bg-ink text-paper border-ink font-medium"
                    : "bg-paper-card text-ink-60 border-ink-60/20 hover:text-ink"
                }`}
              >
                Standard (16px)
              </button>
              <button
                type="button"
                onClick={() => setFontSize("large")}
                className={`px-3 py-1.5 text-xs rounded border transition-colors ${
                  fontSize === "large"
                    ? "bg-ink text-paper border-ink font-medium"
                    : "bg-paper-card text-ink-60 border-ink-60/20 hover:text-ink"
                }`}
              >
                Large (18px)
              </button>
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex items-center justify-end gap-3 pt-4 border-t border-ink-60/10">
          {saveError && <span className="text-xs text-signal">{saveError}</span>}
          <Button size="sm" onClick={handleSavePreferences} disabled={saving}>
            {saving ? "Saving…" : "Save Preferences"}
          </Button>
        </CardFooter>
      </Card>

      {/* 3. Keyboard Shortcuts Helper Card */}
      <Card>
        <CardHeader>
          <CardTitle>Exam Player Keyboard Shortcuts</CardTitle>
          <CardDescription>Rapid controls for paper exam mode.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 bg-paper-card rounded border border-ink-60/15 text-center">
              <span className="font-mono font-bold text-helix text-sm block">1, 2, 3, 4</span>
              <span className="text-ink-60">Select Options A, B, C, D</span>
            </div>
            <div className="p-3 bg-paper-card rounded border border-ink-60/15 text-center">
              <span className="font-mono font-bold text-ink text-sm block">N or →</span>
              <span className="text-ink-60">Next Question</span>
            </div>
            <div className="p-3 bg-paper-card rounded border border-ink-60/15 text-center">
              <span className="font-mono font-bold text-ink text-sm block">P or ←</span>
              <span className="text-ink-60">Previous Question</span>
            </div>
            <div className="p-3 bg-paper-card rounded border border-ink-60/15 text-center">
              <span className="font-mono font-bold text-signal text-sm block">M</span>
              <span className="text-ink-60">Mark for Review</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 4. Minor & Parental Consent (DPDP Act 2023) */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Student Safety & Consent</CardTitle>
              <CardDescription>
                Compliance with Digital Personal Data Protection (DPDP) Act requirements.
              </CardDescription>
            </div>
            <Badge
              tone={
                consentStatus === "verified" ? "helix" : consentStatus === "not_applicable" ? "neutral" : "signal"
              }
            >
              {consentStatus === "verified"
                ? "Verified"
                : consentStatus === "not_applicable"
                ? "Not Applicable"
                : "Action Required"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4 text-sm divide-y divide-ink-60/10">
          <div className="flex items-center justify-between pt-1">
            <span className="text-ink-60">Date of Birth</span>
            <span className="font-mono text-xs text-ink">{profile.date_of_birth ? String(profile.date_of_birth) : "—"}</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Age Category</span>
            <span className="font-medium text-ink">
              {isMinor ? "Minor (Under 18 Years)" : "Adult (18+ Years)"}
            </span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Parental Consent Status</span>
            <Badge
              tone={
                consentStatus === "verified" ? "helix" : consentStatus === "not_applicable" ? "neutral" : "signal"
              }
            >
              {consentStatus === "verified"
                ? "Parental Consent Verified"
                : isMinor
                ? "Parental Verification Pending"
                : "Not Applicable"}
            </Badge>
          </div>
        </CardContent>
      </Card>

      {/* 5. Session & Security Actions */}
      <Card className="border-ink-60/20">
        <CardHeader>
          <CardTitle>Account Security & Session</CardTitle>
          <CardDescription>Manage active session state.</CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-ink-60 leading-relaxed">
            Personal identity records and date of birth are verified during onboarding. To update registration records or request data deletion, contact support or school administration.
          </p>
        </CardContent>
        <CardFooter className="flex justify-between items-center pt-4 border-t border-ink-60/10">
          <span className="text-xs text-ink-60 font-mono">
            Session Status: Active
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleSignOut}
            disabled={loggingOut}
          >
            {loggingOut ? "Signing out…" : "Log Out of Account"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
