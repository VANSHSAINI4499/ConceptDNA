"use client";

import { useState } from "react";
import type { PlatformSettingsResponse } from "@conceptdna/shared-types";
import { ApiError, updatePlatformSettings } from "@/lib/api";
import Button from "@/components/Button";
import Input from "@/components/Input";
import Badge from "@/components/Badge";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import { Toast } from "@/components/feedback/FeedbackComponents";

export default function SettingsClient({
  accessToken,
  initialSettings,
}: {
  accessToken: string;
  initialSettings: PlatformSettingsResponse;
}) {
  const [settings, setSettings] = useState(initialSettings);
  const [form, setForm] = useState({
    platform_name: initialSettings.platform_name,
    support_email: initialSettings.support_email,
    support_phone: initialSettings.support_phone ?? "",
    maintenance_mode: initialSettings.maintenance_mode,
    default_test_seconds_per_question: initialSettings.default_test_seconds_per_question?.toString() ?? "",
    ai_model_choice: initialSettings.ai_model_choice ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      const updated = await updatePlatformSettings(accessToken, {
        platform_name: form.platform_name,
        support_email: form.support_email,
        support_phone: form.support_phone || null,
        maintenance_mode: form.maintenance_mode,
        default_test_seconds_per_question: form.default_test_seconds_per_question
          ? Number(form.default_test_seconds_per_question)
          : undefined,
        ai_model_choice: form.ai_model_choice || null,
      });
      setSettings(updated);
      setToast({ message: "Settings saved.", type: "success" });
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-8">
      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">General</CardTitle>
          <CardDescription>Last updated {new Date(settings.updated_at).toLocaleString("en-US")}{settings.updated_by_name ? ` by ${settings.updated_by_name}` : ""}.</CardDescription>
        </CardHeader>
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Platform name" value={form.platform_name} onChange={(e) => setForm({ ...form, platform_name: e.target.value })} />
          <Input label="Support email" value={form.support_email} onChange={(e) => setForm({ ...form, support_email: e.target.value })} />
          <Input label="Support phone (optional)" value={form.support_phone} onChange={(e) => setForm({ ...form, support_phone: e.target.value })} />
          <label className="flex items-center gap-2 text-sm text-ink">
            <input
              type="checkbox"
              checked={form.maintenance_mode}
              onChange={(e) => setForm({ ...form, maintenance_mode: e.target.checked })}
              className="h-4 w-4 accent-helix"
            />
            Maintenance mode — shows a real banner on every student&apos;s dashboard
          </label>
        </div>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">Test generation</CardTitle>
          <CardDescription>Overrides the real NEET pace constant for every future test generated.</CardDescription>
        </CardHeader>
        <Input
          label="Seconds per question (blank = use the real NEET default, ~66.7s)"
          type="number"
          value={form.default_test_seconds_per_question}
          onChange={(e) => setForm({ ...form, default_test_seconds_per_question: e.target.value })}
        />
      </Card>

      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">AI</CardTitle>
          <CardDescription>Preferred Gemini model — moved to the front of the real fallback chain when set.</CardDescription>
        </CardHeader>
        <Input
          label="Preferred model (optional)"
          value={form.ai_model_choice}
          onChange={(e) => setForm({ ...form, ai_model_choice: e.target.value })}
          placeholder="gemini-3.6-flash"
        />
      </Card>

      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">Secrets</CardTitle>
          <CardDescription>Read-only — configured in the server environment, never editable here.</CardDescription>
        </CardHeader>
        <ul className="space-y-2">
          {settings.secrets.map((s) => (
            <li key={s.name} className="flex items-center justify-between text-sm">
              <span className="text-ink">{s.name}</span>
              <Badge tone={s.configured ? "helix" : "neutral"}>{s.configured ? "Configured" : "Not configured"}</Badge>
            </li>
          ))}
        </ul>
      </Card>

      <div className="flex justify-end">
        <Button onClick={handleSave} loading={saving}>
          Save settings
        </Button>
      </div>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
