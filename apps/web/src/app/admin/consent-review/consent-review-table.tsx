"use client";

import { useState } from "react";
import type { ConsentPendingItem } from "@/lib/api";
import { ApiError, resendConsentLink } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Input } from "@/components/Input";

const STATUS_TONE = {
  pending: "signal",
  verified: "helix",
  rejected: "neutral",
} as const;

export default function ConsentReviewTable({
  accessToken,
  initialItems,
}: {
  accessToken: string;
  initialItems: ConsentPendingItem[];
}) {
  const [items, setItems] = useState(initialItems);
  const [parentEmailDrafts, setParentEmailDrafts] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [links, setLinks] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function handleGenerate(item: ConsentPendingItem) {
    const parentEmail = parentEmailDrafts[item.student_id] ?? item.parent_email ?? "";
    if (!parentEmail.trim()) {
      setErrors((e) => ({ ...e, [item.student_id]: "Enter a parent email first." }));
      return;
    }
    setBusyId(item.student_id);
    setErrors((e) => ({ ...e, [item.student_id]: "" }));
    try {
      const result = await resendConsentLink(accessToken, item.student_id, parentEmail);
      setLinks((l) => ({ ...l, [item.student_id]: result.verification_link }));
      setItems((prev) =>
        prev.map((i) =>
          i.student_id === item.student_id
            ? { ...i, parent_email: result.parent_email, token_expires_at: result.expires_at }
            : i,
        ),
      );
    } catch (err) {
      setErrors((e) => ({
        ...e,
        [item.student_id]: err instanceof ApiError ? err.message : "Could not generate a link.",
      }));
    } finally {
      setBusyId(null);
    }
  }

  async function copyLink(link: string) {
    try {
      await navigator.clipboard.writeText(link);
    } catch {
      // Clipboard API can be unavailable (permissions, non-secure context) —
      // the link is already visible in the box below for manual copy.
    }
  }

  if (items.length === 0) {
    return <p className="text-sm text-ink-60">No students under 18 on record.</p>;
  }

  return (
    <div className="space-y-4">
      {items.map((item) => (
        <div key={item.student_id} className="rounded-xl border border-ink-60/15 bg-paper-card p-5">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-ink">{item.student_name}</span>
                <Badge tone={STATUS_TONE[item.status]}>{item.status}</Badge>
              </div>
              <p className="text-xs text-ink-60 mt-0.5">
                {item.student_email}
                {item.date_of_birth && ` · born ${item.date_of_birth}`}
              </p>
            </div>
            {item.token_expires_at && item.status === "pending" && (
              <span className="text-[11px] text-ink-60 font-mono shrink-0">
                link expires {new Date(item.token_expires_at).toLocaleDateString("en-US")}
              </span>
            )}
          </div>

          {item.status !== "verified" && (
            <div className="mt-4 flex items-end gap-3 flex-wrap">
              <div className="flex-1 min-w-[220px]">
                <Input
                  label="Parent / guardian email"
                  type="email"
                  placeholder={item.parent_email ?? "not provided yet"}
                  value={parentEmailDrafts[item.student_id] ?? item.parent_email ?? ""}
                  onChange={(e) =>
                    setParentEmailDrafts((d) => ({ ...d, [item.student_id]: e.target.value }))
                  }
                />
              </div>
              <Button
                size="sm"
                onClick={() => handleGenerate(item)}
                loading={busyId === item.student_id}
                disabled={busyId === item.student_id}
              >
                Generate Link
              </Button>
            </div>
          )}

          {errors[item.student_id] && <p className="mt-2 text-xs text-signal">{errors[item.student_id]}</p>}

          {links[item.student_id] && (
            <div className="mt-3 flex items-center gap-2 rounded-lg border border-helix/25 bg-helix/5 px-3 py-2">
              <code className="flex-1 text-xs text-ink truncate">{links[item.student_id]}</code>
              <Button variant="secondary" size="xs" onClick={() => copyLink(links[item.student_id])}>
                Copy
              </Button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
