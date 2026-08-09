import { LoadingPage } from "@/components/Loading";
import PageContainer from "@/components/student/PageContainer";

export default function StudentLoading() {
  return (
    <PageContainer>
      <LoadingPage message="Loading student workspace…" />
    </PageContainer>
  );
}
