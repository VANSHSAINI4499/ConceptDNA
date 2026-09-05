import { requireAdmin } from "@/lib/require-admin";
import { getAdaptiveEngineConfig, listAdaptiveEngineVersions } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import AdaptiveEngineClient from "./adaptive-engine-client";

export default async function AdaptiveEnginePage() {
  const { accessToken } = await requireAdmin();
  const [config, versions] = await Promise.all([
    getAdaptiveEngineConfig(accessToken),
    listAdaptiveEngineVersions(accessToken),
  ]);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader
        title="Adaptive Engine"
        subtitle="Tune the real weights/thresholds behind 'AI Recommended' practice generation."
      />
      <div className="mt-8">
        <AdaptiveEngineClient accessToken={accessToken} initialConfig={config} initialVersions={versions} />
      </div>
    </main>
  );
}
