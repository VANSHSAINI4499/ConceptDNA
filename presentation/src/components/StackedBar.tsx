import { motion } from "framer-motion";
import type { PoolSegment } from "../content";

/**
 * A 100% stacked bar — the form for part-to-whole with a handful of named
 * categories.
 *
 * Three rules it follows deliberately:
 *  - colour follows the entity, not its position, so "new ground" keeps the
 *    same aqua in the baseline bar and the adaptive bar even though its share
 *    and its neighbours change;
 *  - segments are separated by a 2px surface gap rather than a border, so the
 *    widths stay the true data values;
 *  - a legend is always present and every segment is directly labelled, so
 *    identity never rests on colour alone.
 *
 * The palette is the validated categorical set — see README. Re-ordering the
 * segments changes which pairs sit adjacent, so it needs the palette validator
 * re-run against the new order.
 */
export default function StackedBar({
  title,
  when,
  segments,
  animate,
}: {
  title: string;
  when: string;
  segments: PoolSegment[];
  animate: boolean;
}) {
  return (
    <div>
      <div className="chart-caption">
        <span className="chart-title">{title}</span>
        <span className="chart-when">{when}</span>
      </div>

      <div className="stack">
        {segments.map((segment, i) => (
          <motion.div
            key={segment.id}
            className="stack-seg"
            style={{ background: segment.color, flexGrow: segment.pct, flexBasis: 0 }}
            initial={false}
            animate={{ scaleX: animate ? 1 : 0 }}
            transition={{ duration: 0.5, delay: animate ? i * 0.07 : 0, ease: [0.22, 1, 0.36, 1] }}
          >
            <motion.span
              className="stack-seg-pct"
              initial={false}
              animate={{ opacity: animate ? 1 : 0 }}
              transition={{ duration: 0.3, delay: animate ? 0.3 + i * 0.07 : 0 }}
            >
              {segment.pct}%
            </motion.span>
          </motion.div>
        ))}
      </div>

      <div className="legend">
        {segments.map((segment) => (
          <span key={segment.id} className="legend-item">
            <span className="legend-swatch" style={{ background: segment.color }} />
            {segment.label}
            <span className="legend-blurb">— {segment.blurb}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
