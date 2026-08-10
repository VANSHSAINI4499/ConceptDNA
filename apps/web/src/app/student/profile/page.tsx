import { requireStudent } from "@/lib/require-student";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import ProfileClient from "./profile-client";

export default async function StudentProfilePage() {
  const { profile, accessToken } = await requireStudent();

  return (
    <PageContainer maxWidth="md">
      <StudentHeader
        title="Student Profile & Settings"
        subtitle="Manage your personal account credentials, exam configuration, and safety compliance."
        badge={{
          tone: profile.consent_status === "verified" || !profile.is_minor ? "helix" : "signal",
          text: "Student Profile",
        }}
      />

      <ProfileClient profile={profile} accessToken={accessToken} />
    </PageContainer>
  );
}
