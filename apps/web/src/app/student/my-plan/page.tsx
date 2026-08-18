import Link from "next/link";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import { CreditCardIcon, CheckIcon } from "@/components/Icons";

export default function MyPlanPage() {
  return (
    <PageContainer>
      <StudentHeader title="My Plan" subtitle="Manage your subscription and billing." />
      <div className="grid grid-cols-1 lg:grid-cols-[1.3fr_1fr] gap-6">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <Badge tone="rank" size="sm">Premium</Badge>
              <span className="flex items-center gap-1.5 text-xs text-ink-60">
                <CreditCardIcon size={13} /> ₹999 / month
              </span>
            </div>
            <CardTitle className="mt-2">Your current plan</CardTitle>
            <CardDescription>Renews automatically. Next billing date not yet available in preview.</CardDescription>
          </CardHeader>
          <ul className="space-y-2.5 mt-2">
            {[
              "Unlimited Mock & Practice Tests",
              "Full Learning DNA analysis",
              "Recovery plan & weak-topic drills",
              "AIR Prediction with confidence range",
            ].map((f) => (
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
            <Button variant="ghost" size="sm">Cancel Subscription</Button>
          </CardFooter>
        </Card>

        <Card>
          <CardTitle as="h3" className="text-base mb-4">Billing History</CardTitle>
          <p className="text-xs text-ink-60">No past invoices yet — this fills in once billing is wired to a real payment gateway.</p>
        </Card>
      </div>
    </PageContainer>
  );
}
