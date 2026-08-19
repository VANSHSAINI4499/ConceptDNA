"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/Button";
import { ArrowLeftIcon, ArrowRightIcon } from "@/components/Icons";

export default function QuestionNav({
  prevHref,
  nextHref,
  position,
  total,
}: {
  prevHref: string | null;
  nextHref: string | null;
  position: number | null;
  total: number;
}) {
  const router = useRouter();

  // Left/Right arrow keys move between questions, same as the buttons —
  // skipped while focus is in a form field so editing text doesn't hijack
  // the arrow keys.
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      const isEditable =
        target &&
        (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable);
      if (isEditable) return;

      if (e.key === "ArrowLeft" && prevHref) {
        e.preventDefault();
        router.push(prevHref);
      } else if (e.key === "ArrowRight" && nextHref) {
        e.preventDefault();
        router.push(nextHref);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [prevHref, nextHref, router]);

  return (
    <div className="flex items-center gap-3">
      {position !== null && (
        <span className="font-mono text-xs text-ink-60">
          {position} of {total}
        </span>
      )}
      <Button
        variant="secondary"
        size="sm"
        leftIcon={<ArrowLeftIcon size={14} />}
        disabled={!prevHref}
        onClick={() => prevHref && router.push(prevHref)}
      >
        Previous
      </Button>
      <Button
        variant="secondary"
        size="sm"
        rightIcon={<ArrowRightIcon size={14} />}
        disabled={!nextHref}
        onClick={() => nextHref && router.push(nextHref)}
      >
        Next
      </Button>
    </div>
  );
}
