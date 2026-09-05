"use client";

import { useState } from "react";
import type { StudentNotificationItem } from "@conceptdna/shared-types";
import { markNotificationRead } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Badge from "@/components/Badge";
import EmptyState from "@/components/EmptyState";
import { BellIcon } from "@/components/Icons";

// Admin-authored HTML is meant for the real email send (Resend), never for
// direct DOM injection here — there's no sanitizer in this app, so this
// in-app preview strips tags and shows plain text instead of risking a
// stored-XSS vector through an admin's own notification body.
function stripHtml(html: string): string {
  return html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
}

export default function NotificationsInboxClient({
  accessToken,
  initialNotifications,
}: {
  accessToken: string;
  initialNotifications: StudentNotificationItem[];
}) {
  const [notifications, setNotifications] = useState(initialNotifications);

  async function handleOpen(n: StudentNotificationItem) {
    if (n.status === "read") return;
    try {
      const updated = await markNotificationRead(accessToken, n.id);
      setNotifications((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
    } catch {
      // Non-critical — a failed read-receipt shouldn't block viewing the message.
    }
  }

  if (notifications.length === 0) {
    return <EmptyState title="No notifications yet" description="You'll see messages from ConceptDNA here." icon={<BellIcon size={24} />} />;
  }

  return (
    <div className="space-y-3">
      {notifications.map((n) => (
        <Card key={n.id} className="cursor-pointer" onClick={() => handleOpen(n)}>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle as="h3" className="text-base">
                {n.subject}
              </CardTitle>
              {n.status !== "read" && <Badge tone="helix">New</Badge>}
            </div>
            <CardDescription>{new Date(n.sent_at).toLocaleString("en-US")}</CardDescription>
          </CardHeader>
          <div className="text-sm text-ink-60">{stripHtml(n.body_html)}</div>
        </Card>
      ))}
    </div>
  );
}
