import React, { useMemo } from 'react';
import {
  ReactFlow,
  Controls,
  Handle,
  Position,
  BaseEdge,
  getBezierPath,
  Node,
  Edge,
} from '@xyflow/react';
import { GitBranch, Users, Activity, Clock, ArrowRight } from 'lucide-react';
import type { CausalNodeItem } from '../types';

type VisualKind = 'possible_cause' | 'contributing_factor' | 'confirmed_observation' | 'symptom_latency' | 'symptom_impact';

const VISUAL_THEME: Record<
  VisualKind,
  {
    label: string;
    stroke: string;
    glow: string;
    bgTop: string;
    bgBot: string;
    textAccent: string;
    pillLabel?: string;
    shape: 'hex' | 'round';
    pillBg?: string;
  }
> = {
  possible_cause: {
    label: 'POSSIBLE CAUSE',
    stroke: '#f59e0b',
    glow: 'rgba(245, 158, 11, 0.48)',
    bgTop: 'rgba(72, 48, 16, 0.78)',
    bgBot: 'rgba(12, 17, 23, 0.96)',
    textAccent: '#fcd34d',
    shape: 'hex',
  },
  contributing_factor: {
    label: 'CONTRIBUTING FACTOR',
    stroke: '#a78bfa',
    glow: 'rgba(167, 139, 250, 0.45)',
    bgTop: 'rgba(46, 30, 82, 0.78)',
    bgBot: 'rgba(12, 17, 23, 0.96)',
    textAccent: '#ddd6fe',
    pillLabel: 'Traffic',
    pillBg: 'rgba(167, 139, 250, 0.16)',
    shape: 'hex',
  },
  confirmed_observation: {
    label: 'CONFIRMED OBSERVATION',
    stroke: '#38bdf8',
    glow: 'rgba(56, 189, 248, 0.48)',
    bgTop: 'rgba(14, 52, 74, 0.74)',
    bgBot: 'rgba(11, 17, 23, 0.96)',
    textAccent: '#7dd3fc',
    pillLabel: 'Propagation',
    pillBg: 'rgba(56, 189, 248, 0.18)',
    shape: 'round',
  },
  symptom_latency: {
    label: 'OBSERVED SYMPTOM',
    stroke: '#fb923c',
    glow: 'rgba(251, 146, 60, 0.45)',
    bgTop: 'rgba(84, 38, 16, 0.72)',
    bgBot: 'rgba(14, 17, 22, 0.96)',
    textAccent: '#fdba74',
    pillLabel: 'Latency',
    pillBg: 'rgba(251, 146, 60, 0.18)',
    shape: 'round',
  },
  symptom_impact: {
    label: 'OBSERVED SYMPTOM',
    stroke: '#ef4444',
    glow: 'rgba(239, 68, 68, 0.56)',
    bgTop: 'rgba(98, 22, 26, 0.76)',
    bgBot: 'rgba(14, 16, 20, 0.96)',
    textAccent: '#fca5a5',
    shape: 'hex',
  },
};

function resolveVisualKind(item: CausalNodeItem, idx: number, total: number): VisualKind {
  if (item.node_type === 'possible_cause') return 'possible_cause';
  if (item.node_type === 'contributing_factor') return 'contributing_factor';
  if (item.node_type === 'confirmed_observation') return 'confirmed_observation';
  const txt = `${item.label} ${item.condition}`.toLowerCase();
  if (idx < total - 1 || txt.includes('latency') || txt.includes('slow') || txt.includes('response')) {
    if (idx < total - 1) return 'symptom_latency';
  }
  return 'symptom_impact';
}

function MiniVisual({ kind, stroke }: { kind: VisualKind; stroke: string }) {
  if (kind === 'possible_cause') return <GitBranch className="w-5 h-5 opacity-90 shrink-0" style={{ color: stroke }} />;
  if (kind === 'contributing_factor') {
    return (
      <svg width="36" height="22" viewBox="0 0 36 22" className="shrink-0">
        {[5, 9, 13, 17, 21, 25, 29, 33].map((x, i) => {
          const h = [7, 11, 16, 10, 18, 13, 15, 9][i];
          return <rect key={x} x={x - 1.5} y={21 - h} width="2.5" height={h} rx="1" fill={stroke} opacity={0.65 + (i % 3) * 0.12} />;
        })}
      </svg>
    );
  }
  if (kind === 'confirmed_observation') {
    return (
      <svg width="42" height="22" viewBox="0 0 42 22" className="shrink-0">
        <path d="M1 16 L8 13 L13 17 L19 7 L24 14 L29 5 L35 12 L41 10" fill="none" stroke={stroke} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (kind === 'symptom_latency') {
    return (
      <svg width="40" height="22" viewBox="0 0 40 22" className="shrink-0">
        <path d="M2 19 Q18 18 28 11 T38 3" fill="none" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
        <path d="M2 19 Q18 18 28 11 T38 3 L38 20 L2 20 Z" fill={stroke} opacity="0.16" />
      </svg>
    );
  }
  return <Users className="w-5 h-5 opacity-90 shrink-0" style={{ color: stroke }} />;
}

function CausalEnergyNode({ data }: any) {
  const kind: VisualKind = data.visualKind;
  const theme = VISUAL_THEME[kind];
  const isSelected = Boolean(data.isSelected);
  const w = 256;
  const h = 158;
  const hexPath = `M 14 26 Q 14 14 26 10 L ${w / 2 - 8} 3 Q ${w / 2} 1 ${w / 2 + 8} 3 L ${w - 26} 10 Q ${w - 14} 14 ${w - 14} 26 L ${w - 4} ${h / 2 - 8} Q ${w - 1} ${h / 2} ${w - 4} ${h / 2 + 8} L ${w - 14} ${h - 26} Q ${w - 14} ${h - 14} ${w - 26} ${h - 10} L ${w / 2 + 8} ${h - 3} Q ${w / 2} ${h - 1} ${w / 2 - 8} ${h - 3} L 26 ${h - 10} Q 14 ${h - 14} 14 ${h - 26} L 4 ${h / 2 + 8} Q 1 ${h / 2} 4 ${h / 2 - 8} Z`;
  const gradId = `cg-${data.id}`;
  const evCount = data.evidence_ids?.length || 0;

  return (
    <div
      className={`causal-energy-node causal-kind-${kind} relative cursor-pointer select-none transition-transform duration-200 hover:scale-[1.03]`}
      style={{
        width: w,
        height: h,
        filter: isSelected
          ? `drop-shadow(0 0 18px ${theme.glow}) drop-shadow(0 0 30px ${theme.glow})`
          : `drop-shadow(0 0 10px ${theme.glow})`,
      }}
    >
      <Handle type="target" position={Position.Left} className="!opacity-0 !w-2 !h-2" />
      <Handle type="source" position={Position.Right} className="!opacity-0 !w-2 !h-2" />

      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 pointer-events-none">
        <defs>
          <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={theme.bgTop} />
            <stop offset="100%" stopColor={theme.bgBot} />
          </linearGradient>
        </defs>
        {theme.shape === 'hex' ? (
          <>
            <path d={hexPath} fill={`url(#${gradId})`} stroke={theme.stroke} strokeWidth={isSelected ? 2.4 : 1.7} />
            <path d={hexPath} fill="none" stroke={theme.textAccent} strokeWidth={0.7} opacity={0.38} transform="translate(11, 6.5) scale(0.9)" />
          </>
        ) : (
          <>
            <rect x="3" y="6" width={w - 6} height={h - 12} rx="22" fill={`url(#${gradId})`} stroke={theme.stroke} strokeWidth={isSelected ? 2.4 : 1.7} />
            <rect x="8" y="11" width={w - 16} height={h - 22} rx="18" fill="none" stroke={theme.textAccent} strokeWidth={0.65} opacity={0.34} />
          </>
        )}
      </svg>

      <div className={`relative z-10 h-full overflow-hidden flex flex-col justify-between ${theme.shape === 'hex' ? 'px-7 py-4' : 'px-5 py-4'}`}>
        <div className="min-w-0">
          <div className="causal-node-eyebrow text-[10px] font-extrabold tracking-[0.08em] uppercase truncate" style={{ color: theme.textAccent }}>
            {theme.label}
          </div>
          <div className="causal-node-title font-display font-extrabold text-[14px] leading-tight mt-1.5 line-clamp-2" style={{ color: '#FFFFFF' }}>
            {data.label}
          </div>
          <div className="causal-node-condition text-[11.5px] font-semibold leading-snug mt-1 line-clamp-2" style={{ color: '#F6EBCE' }}>
            {data.condition}
          </div>
        </div>

        <div className="flex items-end justify-between gap-2 pt-1.5">
          <span className="causal-node-evidence text-[10.5px] font-extrabold font-mono whitespace-nowrap" style={{ color: '#FFFFFF' }}>Evidence: {evCount} Linked</span>
          <MiniVisual kind={kind} stroke={theme.stroke} />
        </div>
      </div>

      {theme.pillLabel && (
        <div
          className="causal-node-pill absolute left-1/2 -translate-x-1/2 -bottom-6 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold border whitespace-nowrap backdrop-blur-md"
          style={{
            backgroundColor: theme.pillBg,
            borderColor: `${theme.stroke}80`,
            color: theme.textAccent,
            boxShadow: `0 0 12px ${theme.glow}`,
          }}
        >
          {kind === 'contributing_factor' && <Activity className="w-2.5 h-2.5" />}
          {kind === 'confirmed_observation' && <ArrowRight className="w-2.5 h-2.5" />}
          {kind === 'symptom_latency' && <Clock className="w-2.5 h-2.5" />}
          {theme.pillLabel}
        </div>
      )}
    </div>
  );
}

function GlowingGradientEdge(props: any) {
  const { id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, data } = props;
  const [edgePath] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, curvature: 0.45 });
  const fromColor = data?.fromColor || '#C47A45';
  const toColor = data?.toColor || '#E5A36B';
  const gradId = `eg-${id}`;

  return (
    <g>
      <defs>
        <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor={fromColor} />
          <stop offset="100%" stopColor={toColor} />
        </linearGradient>
      </defs>
      <path d={edgePath} fill="none" stroke={`url(#${gradId})`} strokeWidth={6} opacity={0.22} strokeLinecap="round" />
      <BaseEdge id={id} path={edgePath} style={{ stroke: `url(#${gradId})`, strokeWidth: 2.2 }} />
      <path d={edgePath} fill="none" stroke="#F0F2E9" strokeWidth={1.6} strokeDasharray="6 30" strokeLinecap="round" opacity={0.78} className="causal-flow-dash" />
      <circle r="3.4" fill="#E5A36B" style={{ filter: `drop-shadow(0 0 6px ${toColor})` }}>
        <animateMotion dur="2.8s" repeatCount="indefinite" path={edgePath} />
      </circle>
    </g>
  );
}

const nodeTypes = { causal: CausalEnergyNode };
const edgeTypes = { glowing: GlowingGradientEdge };

export function CausalFlowGraph({
  chain,
  selectedNodeId,
  onSelectNode,
  height = 430,
}: {
  chain: CausalNodeItem[];
  selectedNodeId?: string | null;
  onSelectNode?: (item: CausalNodeItem) => void;
  height?: number;
}) {
  const { nodes, edges } = useMemo(() => {
    const waveY = [155, 200, 108, 192, 138];
    const spacingX = 312;
    const kinds = chain.map((item, idx) => resolveVisualKind(item, idx, chain.length));

    const n: Node[] = chain.map((item, idx) => ({
      id: item.id,
      type: 'causal',
      position: { x: idx * spacingX + 36, y: waveY[idx % waveY.length] },
      data: { ...item, visualKind: kinds[idx], isSelected: selectedNodeId === item.id },
    }));

    const e: Edge[] = chain.slice(0, -1).map((item, idx) => ({
      id: `ce-${item.id}-${chain[idx + 1].id}`,
      source: item.id,
      target: chain[idx + 1].id,
      type: 'glowing',
      data: {
        fromColor: VISUAL_THEME[kinds[idx]].stroke,
        toColor: VISUAL_THEME[kinds[idx + 1]].stroke,
      },
    }));

    return { nodes: n, edges: e };
  }, [chain, selectedNodeId]);

  return (
    <div
      className="relative w-full rounded-2xl overflow-hidden border border-slate-700/60 causal-grid-bg shadow-[inset_0_0_50px_rgba(6,10,14,0.92)]"
      style={{ height }}
    >
      <svg viewBox="0 0 1200 440" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none opacity-80">
        <defs>
          <linearGradient id="ambientWaveA" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#f59e0b" stopOpacity="0.35" />
            <stop offset="32%" stopColor="#a78bfa" stopOpacity="0.72" />
            <stop offset="62%" stopColor="#38bdf8" stopOpacity="0.65" />
            <stop offset="100%" stopColor="#ef4444" stopOpacity="0.45" />
          </linearGradient>
          <linearGradient id="ambientWaveB" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.16" />
            <stop offset="48%" stopColor="#E5A36B" stopOpacity="0.42" />
            <stop offset="100%" stopColor="#fb923c" stopOpacity="0.22" />
          </linearGradient>
        </defs>
        <path d="M 40 205 C 180 65, 310 65, 420 148 S 680 125, 830 82 S 1060 95, 1180 210" fill="none" stroke="url(#ambientWaveA)" strokeWidth="1.6" />
        <path d="M 60 320 C 260 400, 480 300, 680 345 S 960 390, 1150 285" fill="none" stroke="url(#ambientWaveB)" strokeWidth="1.2" opacity="0.65" />
        <circle cx="235" cy="96" r="5" fill="#f59e0b" className="causal-orb" style={{ filter: 'drop-shadow(0 0 10px #f59e0b)' }} />
        <circle cx="770" cy="100" r="4.5" fill="#38bdf8" className="causal-orb" style={{ filter: 'drop-shadow(0 0 10px #38bdf8)' }} />
        <circle cx="385" cy="358" r="3" fill="#a78bfa" opacity="0.6" />
        <circle cx="945" cy="360" r="3" fill="#ef4444" opacity="0.55" />
      </svg>

      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        fitView
        fitViewOptions={{ padding: 0.16 }}
        onNodeClick={(_, node) => {
          const found = chain.find((c) => c.id === node.id);
          if (found && onSelectNode) onSelectNode(found);
        }}
        proOptions={{ hideAttribution: true }}
      >
        <Controls position="bottom-left" showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
