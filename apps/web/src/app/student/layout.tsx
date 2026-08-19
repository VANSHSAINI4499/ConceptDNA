import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import Sidebar from "@/components/student/Sidebar";

export default async function StudentLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { profile } = await requireStudent();

  // Rules.md: verifiable parental consent is required before collecting
  // anything beyond the signup form from a declared under-18 user. Blocks
  // every /student/* route until consent_status is "verified" — see
  // /consent-pending (outside this layout, so it isn't gated by itself).
  if (profile.is_minor && profile.consent_status !== "verified") {
    redirect("/consent-pending");
  }

  return (
    <div className="flex min-h-screen bg-paper text-ink antialiased">
      {/* Fixed Desktop Sidebar */}
      <Sidebar
        studentName={profile.full_name || "Student"}
        studentEmail={profile.email}
        isMinor={profile.is_minor}
        consentStatus={profile.consent_status}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        {children}
      </div>
    </div>
  );
}
