import { motion } from "framer-motion";
import type { ReactNode } from "react";

/**
 * The one reveal primitive the whole deck uses, so every section animates with
 * the same physics. `show` is driven by the current step — nothing animates on
 * a timer, everything waits for a key press.
 */
export default function Reveal({
  show,
  children,
  y = 14,
  delay = 0,
  className,
}: {
  show: boolean;
  children: ReactNode;
  y?: number;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      className={className}
      initial={false}
      animate={show ? { opacity: 1, y: 0, filter: "blur(0px)" } : { opacity: 0, y, filter: "blur(4px)" }}
      transition={{ duration: 0.42, delay: show ? delay : 0, ease: [0.22, 1, 0.36, 1] }}
      style={{ pointerEvents: show ? "auto" : "none" }}
    >
      {children}
    </motion.div>
  );
}
