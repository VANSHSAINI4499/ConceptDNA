"use client";

import { useRef, useState } from "react";
import Button from "@/components/Button";

interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface OptionImageCropperProps {
  sourceImageUrl: string;
  onConfirm: (rect: Rect) => void;
  onCancel: () => void;
  confirming?: boolean;
}

// Drag-to-select crop tool over the question's already-stored source page
// image. Deliberately manual, no auto-detection of any kind — the whole
// point is a human drawing the exact box around a structural formula/graph,
// never an algorithm guessing one (see the crop-image endpoint's docstring).
//
// Renders the image at its natural size (capped by CSS max-width/height,
// never Next.js `fill`) specifically so the rendered box has no letterboxing
// ambiguity — the drag rect's pixel coordinates in rendered-space map onto
// natural-image-space via a single scale factor per axis.
export default function OptionImageCropper({
  sourceImageUrl,
  onConfirm,
  onCancel,
  confirming = false,
}: OptionImageCropperProps) {
  const imgRef = useRef<HTMLImageElement>(null);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(null);
  const [dragRect, setDragRect] = useState<Rect | null>(null);

  function pointerToImageSpace(e: React.PointerEvent<HTMLDivElement>): { x: number; y: number } | null {
    const img = imgRef.current;
    if (!img) return null;
    const box = img.getBoundingClientRect();
    const x = Math.min(Math.max(e.clientX - box.left, 0), box.width);
    const y = Math.min(Math.max(e.clientY - box.top, 0), box.height);
    return { x, y };
  }

  function handlePointerDown(e: React.PointerEvent<HTMLDivElement>) {
    const point = pointerToImageSpace(e);
    if (!point) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragStart(point);
    setDragRect({ x: point.x, y: point.y, width: 0, height: 0 });
  }

  function handlePointerMove(e: React.PointerEvent<HTMLDivElement>) {
    if (!dragStart) return;
    const point = pointerToImageSpace(e);
    if (!point) return;
    setDragRect({
      x: Math.min(dragStart.x, point.x),
      y: Math.min(dragStart.y, point.y),
      width: Math.abs(point.x - dragStart.x),
      height: Math.abs(point.y - dragStart.y),
    });
  }

  function handlePointerUp() {
    setDragStart(null);
  }

  function handleConfirm() {
    const img = imgRef.current;
    if (!img || !dragRect || dragRect.width < 4 || dragRect.height < 4) return;
    const box = img.getBoundingClientRect();
    const scaleX = img.naturalWidth / box.width;
    const scaleY = img.naturalHeight / box.height;
    onConfirm({
      x: Math.round(dragRect.x * scaleX),
      y: Math.round(dragRect.y * scaleY),
      width: Math.round(dragRect.width * scaleX),
      height: Math.round(dragRect.height * scaleY),
    });
  }

  const hasSelection = !!dragRect && dragRect.width >= 4 && dragRect.height >= 4;

  return (
    <div className="rounded border border-helix/30 bg-helix/5 p-3">
      <p className="text-xs text-ink-60 mb-2">
        Drag a box around the exact graphic for this option, then confirm. Nothing is auto-detected.
      </p>
      <div
        className="relative inline-block max-w-full cursor-crosshair select-none touch-none"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- natural
            sizing needed for exact rendered-box math; Next Image's `fill`
            mode can letterbox and make that math ambiguous. */}
        <img
          ref={imgRef}
          src={sourceImageUrl}
          alt="Source page — drag to select the option's graphic"
          className="block max-h-[480px] max-w-full rounded border border-ink-60/20"
          draggable={false}
        />
        {dragRect && (
          <div
            className="absolute border-2 border-helix bg-helix/20 pointer-events-none"
            style={{ left: dragRect.x, top: dragRect.y, width: dragRect.width, height: dragRect.height }}
          />
        )}
      </div>
      <div className="mt-3 flex items-center gap-2">
        <Button size="sm" onClick={handleConfirm} disabled={!hasSelection || confirming} loading={confirming}>
          Confirm Crop
        </Button>
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={confirming}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
