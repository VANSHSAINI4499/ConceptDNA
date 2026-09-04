import Link from "next/link";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/require-admin";
import { ApiError, findQuestionNeighbors, getQuestion } from "@/lib/api";
import { filtersToQueryString, queryToFilters } from "@/lib/questionQueryParams";
import QuestionEditor from "./question-editor";
import QuestionNav from "./question-nav";

export default async function QuestionDetailPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const rawSearchParams = await searchParams;
  const { accessToken } = await requireAdmin();

  let question;
  try {
    question = await getQuestion(accessToken, id);
  } catch (err) {
    if (err instanceof ApiError) notFound();
    throw err;
  }

  const filters = queryToFilters(rawSearchParams);
  const listPage = Number(rawSearchParams.page) || 1;
  const backHref = `/admin/questions?${filtersToQueryString(filters, listPage)}`;

  const { prevId, nextId, index, total } = await findQuestionNeighbors(accessToken, id, filters);
  const qs = filtersToQueryString(filters);
  const prevHref = prevId ? `/admin/questions/${prevId}${qs ? `?${qs}` : ""}` : null;
  const nextHref = nextId ? `/admin/questions/${nextId}${qs ? `?${qs}` : ""}` : null;

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <Link href={backHref} className="text-sm text-helix underline">
          ← Review queue
        </Link>
        <QuestionNav
          prevHref={prevHref}
          nextHref={nextHref}
          position={index !== -1 ? index + 1 : null}
          total={total}
        />
      </div>

      <h1 className="mt-4 font-serif text-xl">
        Question {question.question_number ?? question.source_question_number ?? "?"}
        {question.source_page_number ? ` · page ${question.source_page_number}` : ""}
      </h1>

      <div className="mt-8">
        <QuestionEditor accessToken={accessToken} initial={question} />
      </div>
    </main>
  );
}
