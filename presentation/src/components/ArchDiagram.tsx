import { motion } from "framer-motion";
import { ARCH_VIEWBOX, archEdges, archLayers, archNodes, type ArchLayer } from "../content";

/**
 * The architecture diagram.
 *
 * Three things make it read as a system rather than a flowchart: nodes are
 * soft rounded cards with a real shadow, connectors are cubic beziers that
 * curve between levels, and each live connector carries a dot travelling
 * along it so the direction of flow is shown rather than labelled with an
 * arrowhead.
 *
 * The travelling dot uses SVG animateMotion rather than JS. It runs on the
 * compositor, costs nothing per frame, and stops existing the moment its edge
 * is hidden.
 */

export const LAYER_COLOR: Record<ArchLayer, string> = {
  client: "#607fc4",
  api: "#5c9b82",
  process: "#c08a5e",
  ai: "#8b7bb8",
  data: "#4e7490",
};

const LAYER_TINT: Record<ArchLayer, string> = {
  client: "#eef2fb",
  api: "#eaf3ef",
  process: "#f9f1e9",
  ai: "#f2effa",
  data: "#ecf1f5",
};

export function ArchLegend() {
  return (
    <div className="arch-legend">
      {archLayers.map((layer) => (
        <span key={layer.id} className="arch-legend-item">
          <span className="arch-legend-swatch" style={{ background: LAYER_COLOR[layer.id] }} />
          {layer.label}
        </span>
      ))}
    </div>
  );
}

export default function ArchDiagram({ step }: { step: number }) {
  return (
    <svg className="arch-svg" viewBox={ARCH_VIEWBOX} preserveAspectRatio="xMidYMid meet">
      <defs>
        {/* One soft drop shadow, reused by every node. */}
        <filter id="nodeShadow" x="-30%" y="-30%" width="160%" height="180%">
          <feDropShadow dx="0" dy="3" stdDeviation="5" floodColor="#172b4d" floodOpacity="0.1" />
        </filter>
      </defs>

      {archEdges.map((edge) => {
        const on = step >= edge.step;
        return (
          <g key={edge.id}>
            <motion.path
              id={`path-${edge.id}`}
              d={edge.path}
              fill="none"
              stroke="#c2c8d6"
              strokeWidth={1.75}
              strokeLinecap="round"
              strokeDasharray={edge.dashed ? "6 6" : undefined}
              initial={false}
              animate={{ pathLength: on ? 1 : 0, opacity: on ? 1 : 0 }}
              transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
            />

            {on && (
              <circle r="3.4" fill="#607fc4">
                <animateMotion
                  dur={`${edge.dur ?? 2.4}s`}
                  repeatCount="indefinite"
                  path={edge.path}
                  begin="0.4s"
                />
                <animate
                  attributeName="opacity"
                  values="0;1;1;0"
                  dur={`${edge.dur ?? 2.4}s`}
                  repeatCount="indefinite"
                  begin="0.4s"
                />
              </circle>
            )}

            <motion.text
              className="edge-label"
              x={edge.lx}
              y={edge.ly}
              fontSize={12.5}
              initial={false}
              animate={{ opacity: on ? 1 : 0 }}
              transition={{ duration: 0.4, delay: on ? 0.35 : 0 }}
            >
              {edge.label}
            </motion.text>
          </g>
        );
      })}

      {archNodes.map((node) => {
        const on = step >= node.step;
        const color = LAYER_COLOR[node.layer];
        return (
          <motion.g
            key={node.id}
            initial={false}
            animate={{ opacity: on ? 1 : 0, scale: on ? 1 : 0.94 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            style={{ transformOrigin: `${node.x + node.w / 2}px ${node.y + node.h / 2}px` }}
          >
            <rect
              x={node.x}
              y={node.y}
              width={node.w}
              height={node.h}
              rx={14}
              fill="#ffffff"
              stroke="rgba(23,43,77,0.08)"
              strokeWidth={1}
              filter="url(#nodeShadow)"
            />
            {/* A tinted cap on the left edge carries the layer colour without
                flooding the whole card. */}
            <rect x={node.x} y={node.y} width={5} height={node.h} rx={2.5} fill={color} />
            <rect
              x={node.x + 5}
              y={node.y}
              width={node.w - 5}
              height={node.h}
              rx={13}
              fill={LAYER_TINT[node.layer]}
              opacity={0.55}
            />
            <text
              className="node-label"
              x={node.x + node.w / 2 + 2}
              y={node.y + node.h / 2 - 2}
              textAnchor="middle"
              fontSize={17}
            >
              {node.label}
            </text>
            <text
              className="node-sub"
              x={node.x + node.w / 2 + 2}
              y={node.y + node.h / 2 + 17}
              textAnchor="middle"
              fontSize={11}
            >
              {node.sub}
            </text>
          </motion.g>
        );
      })}
    </svg>
  );
}
