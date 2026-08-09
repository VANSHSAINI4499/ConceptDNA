"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { ProfileResponse } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";

interface ProfileClientProps {
  profile: ProfileResponse;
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

export default function ProfileClient({ profile }: ProfileClientProps) {
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState<boolean>(false);

  async function handleSignOut() {
    setLoggingOut(true);
    try {
      const supabase = createClient();
      await supabase.auth.signOut();
      router.push("/auth/login");
    } catch {
      setLoggingOut(false);
    }
  }

  const isMinor = profile.is_minor ?? false;
  const consentStatus = profile.consent_status ?? (isMinor ? "pending" : "verified");

  return (
    <div className="space-y-6">
      {/* 1. Account Details */}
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

      {/* 2. Exam Preferences */}
      <Card>
        <CardHeader>
          <CardTitle>Exam Configuration</CardTitle>
          <CardDescription>Target curriculum and test evaluation specifications.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 text-sm divide-y divide-ink-60/10">
          <div className="flex items-center justify-between pt-1">
            <span className="text-ink-60">Target Examination</span>
            <span className="font-medium text-ink">NEET UG</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Subject Domains</span>
            <span className="text-ink">Physics, Chemistry, Botany, Zoology</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Default Marking Scheme</span>
            <span className="font-mono text-xs text-ink">+4 Correct / -1 Incorrect / 0 Unattempted</span>
          </div>

          <div className="flex items-center justify-between pt-3">
            <span className="text-ink-60">Exam Pacing Target</span>
            <span className="font-mono text-xs text-ink">60 seconds / question</span>
          </div>
        </CardContent>
      </Card>

      {/* 3. Minor & Parental Consent (DPDP Act 2023) */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Student Safety & Consent</CardTitle>
              <CardDescription>
                Compliance with Digital Personal Data Protection (DPDP) Act requirements.
              </CardDescription>
            </div>
            <Badge tone={consentStatus === "verified" ? "helix" : "signal"}>
              {consentStatus === "verified" ? "Verified" : "Action Required"}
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
            <Badge tone={consentStatus === "verified" ? "helix" : "signal"}>
              {consentStatus === "verified"
                ? "Parental Consent Verified"
                : isMinor
                ? "Parental Verification Pending"
                : "Not Applicable"}
            </Badge>
          </div>
        </CardContent>
      </Card>

      {/* 4. Session & Security Actions */}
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
