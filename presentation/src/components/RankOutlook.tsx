import { motion } from "framer-motion";
import { TrendingUp } from "lucide-react";
import { rankOutlook } from "../content";

/**
 * Rank Outlook card.
 *
 * Replaces the earlier band that printed `rank_low` / `rank_high` literally.
 * Field names are an API detail; a student sees "Best-case" and
 * "Conservative" instead.
 *
 * Two things it deliberately does not do: it never derives a single predicted
 * rank from the two bounds, because the service has no such field and
 * inventing one would imply precision the model does not have; and it never
 * falls back to placeholder numbers, rendering the insufficient-data state
 * instead when the service reports no estimate.
 */

/** Indian digit grouping, which is what a NEET rank is read in. */
const fmt = new Intl.NumberFormat("en-IN");

export default function RankOutlook() {
  const o = rankOutlook;

  // The interval the student has now, against the widest the model ever shows.
  const widest = o.widthByPapers[0];
  const current = o.widthByPapers[Math.min(o.papersCompleted, o.widthByPapers.length) - 1] ?? widest;
  // Rendered as the share of the track the band occupies, so a tighter
  // interval is visibly a shorter band.
  const bandWidth = Math.max(0.18, current / widest);

  if (!o.available) {
    return (
      <div className="rank-card">
        <div className="rank-head">
          <div>
            <h3 className="rank-title">Your Rank Outlook</h3>
            <p className="rank-sub">{o.emptyNote}</p>
          </div>
          <span className="rank-status" data-state="empty">
            No estimate yet
          </span>
        </div>
        <div className="rank-track" aria-hidden>
          <div className="rank-track-empty" />
        </div>
      </div>
    );
  }

  return (
    <div className="rank-card">
      <div className="rank-head">
        <div>
          <h3 className="rank-title">Your Rank Outlook</h3>
          <p className="rank-sub">{o.subtitle}</p>
        </div>
        <span className="rank-status">
          <TrendingUp size={12} strokeWidth={2.2} aria-hidden />
          {o.status}
        </span>
      </div>

      <div className="rank-metrics">
        <div className="rank-metric">
          <div className="rank-metric-label">Best-case estimate</div>
          <div className="rank-metric-value">{fmt.format(o.rankLow)}</div>
        </div>
        <div className="rank-metric-sep" aria-hidden />
        <div className="rank-metric">
          <div className="rank-metric-label">Conservative estimate</div>
          <div className="rank-metric-value">{fmt.format(o.rankHigh)}</div>
        </div>
      </div>

      <div className="rank-track">
        {/* Animates from the widest interval the model shows to the one this
            student has earned, so the narrowing is the point rather than
            decoration. */}
        <motion.div
          className="rank-band-fill"
          initial={{ scaleX: 1 }}
          animate={{ scaleX: bandWidth }}
          transition={{ duration: 0.9, delay: 0.25, ease: [0.22, 1, 0.36, 1] }}
        />
      </div>

      <div className="rank-scale">
        <span>{fmt.format(o.rankLow)}</span>
        <span className="rank-scale-mid">
          {o.papersCompleted} full-length {o.papersCompleted === 1 ? "paper" : "papers"} so far
        </span>
        <span>{fmt.format(o.rankHigh)}</span>
      </div>

      <p className="rank-foot">{o.note}</p>
    </div>
  );
}
