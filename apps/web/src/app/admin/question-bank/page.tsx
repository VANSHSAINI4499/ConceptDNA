import AdminStubPage from "@/components/admin/AdminStubPage";
import { BookOpenIcon } from "@/components/Icons";

export default function QuestionBankPage() {
  return (
    <AdminStubPage
      title="Question Bank"
      subtitle="Browse and search the published question bank."
      icon={<BookOpenIcon size={22} />}
      description="A searchable browser over approved questions — distinct from the pending-review queue — isn't wired to a real endpoint yet."
      actionLabel="Open Review Queue"
      actionHref="/admin/questions"
    />
  );
}
