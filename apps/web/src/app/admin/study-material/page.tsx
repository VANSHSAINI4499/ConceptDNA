import { requireAdmin } from "@/lib/require-admin";
import { listChapters, listStudyMaterial, listSubjects } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import StudyMaterialClient from "./study-material-client";

export default async function StudyMaterialPage() {
  const { accessToken } = await requireAdmin();
  const [subjects, chapters, materials] = await Promise.all([
    listSubjects(accessToken, { page_size: 100, is_active: true }),
    listChapters(accessToken, { page_size: 100, is_active: true }),
    listStudyMaterial(accessToken),
  ]);

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader
        title="Study Material"
        subtitle="Upload and manage notes, formula sheets, and video links, mapped to subject and chapter."
      />
      <div className="mt-8">
        <StudyMaterialClient
          accessToken={accessToken}
          subjects={subjects.items}
          chapters={chapters.items}
          initialMaterials={materials.items}
        />
      </div>
    </main>
  );
}
