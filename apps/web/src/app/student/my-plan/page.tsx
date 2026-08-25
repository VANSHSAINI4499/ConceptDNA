import Link from "next/link";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import { CreditCardIcon, CheckIcon } from "@/components/Icons";
import { requireStudent } from "@/lib/require-student";
import { getBillingStatus, listPayments } from "@/lib/api";

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}

const PAYMENT_STATUS_TONE: Record<string, "helix" | "signal" | "neutral"> = {
  successful: "helix",
  pending: "signal",
  failed: "neutral",
};

export default async function MyPlanPage() {
  const { accessToken } = await requireStudent();
  const [status, payments] = await Promise.all([getBillingStatus(accessToken), listPayments(accessToken)]);

  return (
    <PageContainer>
      <StudentHeader title="My Plan" subtitle="Manage your subscription and billing." />
      <div className="grid grid-cols-1 lg:grid-cols-[1.3fr_1fr] gap-6">
        <Card>
          {status.plan_status === "active" && status.plan ? (
            <>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <Badge tone="rank" size="sm">{status.plan.name}</Badge>
                  <span className="flex items-center gap-1.5 text-xs text-ink-60">
                    <CreditCardIcon size={13} /> ₹{status.plan.price_inr} / {status.plan.validity_days} days
                  </span>
                </div>
                <CardTitle className="mt-2">Your current plan</CardTitle>
                <CardDescription>
                  {status.plan_expires_at
                    ? `Access valid until ${formatDate(status.plan_expires_at)}.`
                    : "Active."}
                </CardDescription>
              </CardHeader>
              <ul className="space-y-2.5 mt-2">
                {status.plan.features.map((f) => (
                  <li key={f} className="flex items-center gap-2.5 text-sm text-ink-60">
                    <CheckIcon size={14} className="text-helix shrink-0" />
                    {f}
                  </li>
                ))}
              </ul>
              <CardFooter>
                <Link href="/onboarding/plans">
                  <Button variant="secondary" size="sm">Change Plan</Button>
                </Link>
              </CardFooter>
            </>
          ) : (
            <>
              <CardHeader>
                <Badge tone={status.plan_status === "expired" ? "signal" : "neutral"} size="sm">
                  {status.plan_status === "expired" ? "Expired" : "No active plan"}
                </Badge>
                <CardTitle className="mt-2">
                  {status.plan_status === "expired" ? "Your access has expired" : "You don't have a plan yet"}
                </CardTitle>
                <CardDescription>
                  {status.plan_status === "expired"
                    ? "Renew to get back into your dashboard and tests."
                    : "Choose a plan to unlock your dashboard and tests."}
                </CardDescription>
              </CardHeader>
              <CardFooter>
                <Link href="/onboarding/plans">
                  <Button size="sm">{status.plan_status === "expired" ? "Renew Plan" : "View Plans"}</Button>
                </Link>
              </CardFooter>
            </>
          )}
        </Card>

        <Card>
          <CardTitle as="h3" className="text-base mb-4">Billing History</CardTitle>
          {payments.length === 0 ? (
            <p className="text-xs text-ink-60">No payments yet.</p>
          ) : (
            <ul className="space-y-3">
              {payments.map((p) => (
                <li key={p.id} className="flex items-center justify-between text-sm">
                  <div>
                    <p className="text-ink font-medium">{p.plan.name}</p>
                    <p className="text-xs text-ink-60 font-mono">{formatDate(p.created_at)}</p>
                    {p.status === "successful" && (
                      <p className="text-[11px] text-ink-60 mt-0.5">
                        {p.confirmation_email_sent_at
                          ? `Receipt emailed ${formatDate(p.confirmation_email_sent_at)}`
                          : "Receipt email pending"}
                      </p>
                    )}
                  </div>
                  <div className="text-right">
                    <p className="font-mono text-ink">₹{p.amount_inr}</p>
                    <Badge tone={PAYMENT_STATUS_TONE[p.status] ?? "neutral"} size="sm">
                      {p.status}
                    </Badge>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </PageContainer>
  );
}
