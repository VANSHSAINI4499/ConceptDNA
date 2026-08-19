import AdminStubPage from "@/components/admin/AdminStubPage";
import { SparklesIcon } from "@/components/Icons";

export default function AiQuestionStudioPage() {
  return (
    <AdminStubPage
      title="AI Question Studio"
      subtitle="Generate new questions on demand with AI."
      icon={<SparklesIcon size={22} />}
      description="On-demand AI question generation isn't built — question supply currently comes only from PDF extraction (Upload → Review Queue)."
      actionLabel="Upload a Paper"
      actionHref="/admin/upload"
    />
  );
}
