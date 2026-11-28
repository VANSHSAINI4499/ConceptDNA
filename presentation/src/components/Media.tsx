import { useState } from "react";
import { ImageIcon } from "lucide-react";

/**
 * Prefixes a public/ path with the deploy base.
 *
 * Vite rewrites imported assets but not plain runtime strings, so these have
 * to be prefixed by hand or they break the moment the deck is served from a
 * sub-path. It must be the exact `import.meta.env.BASE_URL` form: Vite
 * substitutes that literally at build time, and anything fancier (optional
 * chaining, a destructure) silently falls through to the wrong value.
 */
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path}`;

/**
 * Image slots that degrade well.
 *
 * Neither the photographs nor the app captures are in the repo yet. Rather
 * than ship broken image icons, each slot renders a designed fallback until a
 * real file is dropped at its path. Drop the file in, reload, and it appears.
 * Nothing else has to change.
 */

export function Photo({
  src,
  alt,
  aspect = "4 / 5",
  hint,
}: {
  src: string;
  alt: string;
  aspect?: string;
  hint: string;
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div className="photo" style={{ aspectRatio: aspect }}>
      {failed ? (
        <div className="photo-fallback">
          <ImageIcon size={28} strokeWidth={1.4} aria-hidden />
          <span className="photo-fallback-note">{hint}</span>
        </div>
      ) : (
        <img src={asset(src)} alt={alt} onError={() => setFailed(true)} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------ */

type WireKind = "dashboard" | "test" | "upload" | "review" | "landing";

/**
 * A browser window around either a real capture or a low fidelity wireframe.
 *
 * `ratio` and `fit` default to the product-section values, so those panels are
 * unaffected. Pass the capture's own ratio with fit="contain" when the whole
 * screen has to be visible: frame and asset then agree, so nothing is cropped
 * and no letterbox bars appear either.
 */
export function BrowserFrame({
  src,
  route,
  wire,
  alt,
  ratio,
  fit = "cover",
}: {
  src: string;
  route: string;
  wire: WireKind;
  alt: string;
  ratio?: number;
  fit?: "cover" | "contain";
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div className="browser">
      <div className="browser-bar">
        <div className="browser-dots">
          <span className="browser-dot" />
          <span className="browser-dot" />
          <span className="browser-dot" />
        </div>
        <div className="browser-url">conceptdna.app{route}</div>
      </div>
      <div
        className="browser-body"
        style={ratio ? { aspectRatio: `${ratio} / 1` } : undefined}
      >
        {failed ? (
          <Wireframe kind={wire} />
        ) : (
          <img
            src={asset(src)}
            alt={alt}
            onError={() => setFailed(true)}
            style={fit === "contain" ? { objectFit: "contain", objectPosition: "center" } : undefined}
          />
        )}
      </div>
    </div>
  );
}

/**
 * Deliberately low fidelity. It reads as a diagram of the screen's layout,
 * which is honest, rather than as a fake screenshot.
 */
function Wireframe({ kind }: { kind: WireKind }) {
  return (
    <div className="wire">
      <div className="wire-side">
        <div className="wire-block" style={{ height: "14%" }} />
        <div className="wire-line" style={{ width: "80%" }} />
        <div className="wire-line" style={{ width: "66%" }} />
        <div className="wire-line" style={{ width: "74%" }} />
        <div className="wire-line" style={{ width: "58%" }} />
      </div>

      <div className="wire-main">
        {kind === "test" && (
          <>
            <div className="wire-row" style={{ height: "12%" }}>
              <div className="wire-block" style={{ flex: 3 }} />
              <div className="wire-block wire-green" style={{ flex: 1 }} />
            </div>
            <div className="wire-block" style={{ flex: 1.6 }} />
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block wire-accent" style={{ flex: 1 }} />
            </div>
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
            </div>
          </>
        )}

        {kind === "upload" && (
          <>
            <div className="wire-block wire-accent" style={{ flex: 1.4 }} />
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
            </div>
            <div className="wire-block" style={{ flex: 1 }} />
            <div className="wire-block" style={{ flex: 1 }} />
          </>
        )}

        {kind === "dashboard" && (
          <>
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block wire-green" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
            </div>
            <div className="wire-block" style={{ flex: 2 }} />
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block" style={{ flex: 2 }} />
              <div className="wire-block wire-accent" style={{ flex: 1 }} />
            </div>
          </>
        )}

        {kind === "landing" && (
          <>
            <div className="wire-row" style={{ height: "14%" }}>
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block wire-accent" style={{ width: "18%" }} />
            </div>
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block" style={{ flex: 1.2 }} />
              <div className="wire-block wire-accent" style={{ flex: 1 }} />
            </div>
            <div className="wire-row" style={{ height: "22%" }}>
              <div className="wire-block wire-green" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 1 }} />
            </div>
          </>
        )}

        {kind === "review" && (
          <>
            <div className="wire-block" style={{ flex: 1 }} />
            <div className="wire-block wire-accent" style={{ flex: 2 }} />
            <div className="wire-row" style={{ flex: 1 }}>
              <div className="wire-block wire-green" style={{ flex: 1 }} />
              <div className="wire-block" style={{ flex: 2 }} />
            </div>
          </>
        )}
      </div>

      <span className="wire-tag">layout preview</span>
    </div>
  );
}
