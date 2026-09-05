import type { StudentAnnouncementItem } from "@conceptdna/shared-types";
import { MegaphoneIcon } from "@/components/Icons";

export function AnnouncementBanner({ announcements }: { announcements: StudentAnnouncementItem[] }) {
  if (announcements.length === 0) return null;

  return (
    <div className="space-y-3">
      {announcements.map((a) => (
        <div key={a.id} className="flex items-start gap-3 rounded-lg border border-helix/30 bg-helix/5 px-4 py-3">
          <MegaphoneIcon size={18} className="mt-0.5 shrink-0 text-helix" />
          <div>
            <p className="text-sm font-medium text-ink">{a.title}</p>
            <p className="mt-0.5 text-sm text-ink-60">{a.body}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
