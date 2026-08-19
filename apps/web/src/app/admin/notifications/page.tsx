"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import { Textarea } from "@/components/forms/FormControls";

export default function NotificationsPage() {
  const [message, setMessage] = useState("");

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">Notifications</h1>
      <p className="mt-1 text-sm text-ink-60">Send a targeted notice to a student segment.</p>

      <Card className="mt-8">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Targeted Notification</CardTitle>
          <CardDescription>E.g. students with a pending consent gate.</CardDescription>
        </CardHeader>
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm text-ink-60">Audience</span>
            <select className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix">
              <option>All Students</option>
              <option>Consent Pending</option>
              <option>Inactive 7+ Days</option>
              <option>At-Risk (Accuracy &lt; 50%)</option>
            </select>
          </label>
          <Textarea
            label="Message"
            placeholder="e.g. Your Diagnostic Test results are ready to review."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />
          <div className="flex justify-end">
            <Button disabled={!message.trim()}>Send Notification</Button>
          </div>
        </div>
      </Card>
    </main>
  );
}
