import { requireAdmin } from "@/lib/require-admin";
import { listChapters, listSubjects } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import ChaptersClient from "./chapters-client";

export default async function ChaptersPage() {
  const { accessToken } = await requireAdmin();
  const [subjects, chapters] = await Promise.all([
    listSubjects(accessToken, { page_size: 100 }),
    listChapters(accessToken, { page_size: 100 }),
  ]);

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader
        title="Chapters"
        subtitle="Manage the chapter/topic taxonomy under each subject, with ordering and exam weightage."
      />
      <div className="mt-8">
        <ChaptersClient accessToken={accessToken} subjects={subjects.items} initialChapters={chapters.items} />
      </div>
    </main>
  );
}
