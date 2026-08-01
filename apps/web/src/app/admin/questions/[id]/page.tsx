import Link from "next/link";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/require-admin";
import { ApiError, getQuestion } from "@/lib/api";
import QuestionEditor from "./question-editor";

export default async function QuestionDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { accessToken } = await requireAdmin();

  let question;
  try {
    question = await getQuestion(accessToken, id);
  } catch (err) {
    if (err instanceof ApiError) notFound();
    throw err;
  }

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <Link href="/admin/questions" className="text-sm text-helix underline">
        ← Review queue
      </Link>

      <h1 className="mt-4 font-serif text-xl">
        Question {question.source_question_number ?? ""}
        {question.source_page_number ? ` · page ${question.source_page_number}` : ""}
      </h1>

      <div className="mt-8">
        <QuestionEditor accessToken={accessToken} initial={question} />
      </div>
    </main>
  );
}
