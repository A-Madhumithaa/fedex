import React, { useMemo } from 'react';
import {
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  Handle,
  Position,
  BaseEdge,
  getBezierPath,
  Node,
  Edge,
} from '@xyflow/react';
import {
  Cpu, HardDrive, Globe, FileText, Link2, Database, ShieldCheck,
  Code2, Bug, Activity, GitCommit, Server, AlertTriangle, CheckCircle2,
  ArrowRight, UserCheck, ZoomIn, ZoomOut, Maximize2, Share2,
} from 'lucide-react';
import type { AgentFinding, AgentTask } from '../types';

export const AGENT_VISUAL_MAP: Record<string, { color: string; glow: string; icon: any }> = {
  supervisor: { color: '#E5A36B', glow: 'rgba(229,163,107,0.58)', icon: UserCheck },
  code_analysis_agent: { color: '#a78bfa', glow: 'rgba(167,139,250,0.48)', icon: Code2 },
  bug_detection_agent: { color: '#fb7185', glow: 'rgba(251,113,133,0.48)', icon: Bug },
  cpu_agent: { color: '#38bdf8', glow: 'rgba(56,189,248,0.52)', icon: Cpu },
  memory_agent: { color: '#fbbf24', glow: 'rgba(251,191,36,0.48)', icon: Database },
  disk_agent: { color: '#5eead4', glow: 'rgba(94,234,212,0.45)', icon: HardDrive },
  network_agent: { color: '#60a5fa', glow: 'rgba(96,165,250,0.46)', icon: Globe },
  process_log_agent: { color: '#fb923c', glow: 'rgba(251,146,60,0.48)', icon: FileText },
  api_agent: { color: '#2dd4bf', glow: 'rgba(45,212,191,0.5)', icon: Link2 },
  database_agent: { color: '#818cf8', glow: 'rgba(129,140,248,0.48)', icon: Database },
  security_agent: { color: '#34d399', glow: 'rgba(52,211,153,0.5)', icon: ShieldCheck },
  dependency_agent: { color: '#c084fc', glow: 'rgba(192,132,252,0.46)', icon: Server },
  service_health_agent: { color: '#22c55e', glow: 'rgba(34,197,94,0.48)', icon: Activity },
  dependency_change_agent: { color: '#f59e0b', glow: 'rgba(245,158,11,0.46)', icon: GitCommit },
  verifier_agent: { color: '#10b981', glow: 'rgba(16,185,129,0.52)', icon: ShieldCheck },
};

function SupervisorGraphNode({ data }: any) {
  return (
    <div
      className="relative px-5 py-3 rounded-2xl border-2 border-[#E5A36B] bg-gradient-to-r from-[#2c2115] via-[#1c232b] to-[#173628] flex items-center gap-3.5 min-w-[235px]"
      style={{ boxShadow: '0 0 32px rgba(229,163,107,0.42), 0 0 56px rgba(56,189,248,0.14)' }}
    >
      <Handle type="source" position={Position.Bottom} className="!opacity-0 !w-2 !h-2" />
      <div className="w-11 h-11 rounded-xl bg-[#E5A36B]/22 border border-[#E5A36B]/70 flex items-center justify-center text-[#F0CFAF] shrink-0 shadow-[0_0_16px_rgba(229,163,107,0.46)]">
        <UserCheck className="w-6 h-6" />
      </div>
      <div className="text-left">
        <div className="font-display font-bold text-sm text-[#F0F2E9] leading-tight">Supervisor Agent</div>
        <div className="text-[11px] text-[#E5A36B] mt-0.5">{data.subtitle}</div>
      </div>
    </div>
  );
}

function SpecialistGraphNode({ data }: any) {
  const vis = AGENT_VISUAL_MAP[data.agent_id] || AGENT_VISUAL_MAP.code_analysis_agent;
  const Icon = vis.icon;
  const selected = Boolean(data.selected);
  const done = data.status === 'completed';

  return (
    <div
      className={`relative px-4 py-3.5 rounded-2xl border bg-gradient-to-b from-[#141E26]/95 to-[#0B1117]/98 cursor-pointer transition-all duration-200 w-[166px] text-center ${
        selected ? 'scale-[1.05]' : 'hover:scale-[1.03]'
      }`}
      style={{
        borderColor: selected ? '#E5A36B' : `${vis.color}aa`,
        boxShadow: selected
          ? `0 0 26px ${vis.glow}, inset 0 0 18px ${vis.color}22`
          : `0 0 18px ${vis.color}26, inset 0 0 12px ${vis.color}12`,
      }}
    >
      <Handle type="target" position={Position.Top} className="!opacity-0 !w-2 !h-2" />
      <Handle type="source" position={Position.Bottom} className="!opacity-0 !w-2 !h-2" />

      <span
        className="absolute top-2.5 right-2.5 w-4 h-4 rounded-full flex items-center justify-center"
        style={{ backgroundColor: done ? 'rgba(34,197,94,0.22)' : 'rgba(239,68,68,0.22)' }}
      >
        <CheckCircle2 className="w-3 h-3" style={{ color: done ? '#4ade80' : '#f87171' }} />
      </span>

      <div
        className="w-9 h-9 rounded-xl flex items-center justify-center mx-auto mb-2 border"
        style={{ backgroundColor: `${vis.color}22`, borderColor: `${vis.color}70`, color: vis.color }}
      >
        <Icon className="w-5 h-5" />
      </div>
      <div className="font-display font-bold text-xs text-[#F0F2E9] leading-tight truncate">{data.shortName}</div>
      <div className="text-[10px] text-[#B6C4CF] mt-1 leading-snug line-clamp-2 min-h-[28px]">{data.shortFinding}</div>
    </div>
  );
}

function RootCauseGraphNode({ data }: any) {
  return (
    <div
      className="relative px-5 py-3 rounded-2xl border-2 border-[#ef4444] bg-gradient-to-r from-[#361317] via-[#1c161b] to-[#361317] flex items-center gap-3.5 min-w-[275px] max-w-[330px] cursor-pointer hover:scale-[1.03] transition-transform"
      style={{ boxShadow: '0 0 30px rgba(239,68,68,0.45)' }}
    >
      <Handle type="target" position={Position.Top} className="!opacity-0 !w-2 !h-2" />
      <div className="w-10 h-10 rounded-xl bg-red-500/20 border border-red-400/60 flex items-center justify-center text-red-400 shrink-0">
        <AlertTriangle className="w-5 h-5" />
      </div>
      <div className="min-w-0 flex-1 text-left">
        <div className="font-display font-bold text-sm text-[#F0F2E9] leading-tight">Root Cause Identified</div>
        <div className="text-[11px] text-red-300 truncate mt-0.5">{data.label}</div>
      </div>
      <span className="w-7 h-7 rounded-full bg-red-500/20 border border-red-400/50 flex items-center justify-center text-[#F0F2E9] shrink-0">
        <ArrowRight className="w-4 h-4" />
      </span>
    </div>
  );
}

function DottedColorEdge(props: any) {
  const { id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, data } = props;
  const [edgePath] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  const c = data?.color || '#E5A36B';
  return (
    <g>
      <path d={edgePath} fill="none" stroke={c} strokeWidth={4} opacity={0.14} />
      <BaseEdge id={id} path={edgePath} style={{ stroke: c, strokeWidth: 1.8, strokeDasharray: '4 4' }} className="causal-flow-dash" />
    </g>
  );
}

function SolidGlowEdge(props: any) {
  const { id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, data } = props;
  const [edgePath] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  const c = data?.color || '#E5A36B';
  const gradId = `sge-${id}`;
  return (
    <g>
      <defs>
        <linearGradient id={gradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={c} />
          <stop offset="100%" stopColor="#ef4444" />
        </linearGradient>
      </defs>
      <path d={edgePath} fill="none" stroke={`url(#${gradId})`} strokeWidth={5} opacity={0.18} />
      <BaseEdge id={id} path={edgePath} style={{ stroke: `url(#${gradId})`, strokeWidth: 2 }} />
      <circle r="3" fill={c} style={{ filter: `drop-shadow(0 0 6px ${c})` }}>
        <animateMotion dur="2.6s" repeatCount="indefinite" path={edgePath} />
      </circle>
    </g>
  );
}

const nodeTypes = { supervisor: SupervisorGraphNode, specialist: SpecialistGraphNode, rootCause: RootCauseGraphNode };
const edgeTypes = { dotted: DottedColorEdge, solidGlow: SolidGlowEdge };

function InnerFlow({
  tasks,
  findings,
  rootCauseTitle,
  selectedAgentId,
  onSelectAgent,
  onOpenRootCause,
}: {
  tasks: AgentTask[];
  findings: AgentFinding[];
  rootCauseTitle?: string;
  selectedAgentId: string | null;
  onSelectAgent: (agentId: string) => void;
  onOpenRootCause?: () => void;
}) {
  const { zoomIn, zoomOut, fitView } = useReactFlow();

  const { nodes, edges } = useMemo(() => {
    const specialists = tasks.slice(0, 6);
    const spacing = 192;
    const totalW = Math.max(1, specialists.length) * spacing;
    const centerX = totalW / 2;

    const n: Node[] = [
      {
        id: 'supervisor',
        type: 'supervisor',
        position: { x: centerX - 118, y: 14 },
        data: { subtitle: `Analyzing · ${tasks.length} specialist(s)` },
      },
    ];
    const e: Edge[] = [];

    specialists.forEach((t, idx) => {
      const f = findings.find((x) => x.agent_id === t.agent_id);
      n.push({
        id: t.agent_id,
        type: 'specialist',
        position: { x: idx * spacing + 14, y: 136 },
        data: {
          agent_id: t.agent_id,
          shortName: t.agent_name,
          shortFinding: f ? f.title : t.current_task,
          status: t.status,
          selected: selectedAgentId === t.agent_id,
        },
      });
      const vis = AGENT_VISUAL_MAP[t.agent_id] || AGENT_VISUAL_MAP.code_analysis_agent;
      e.push({ id: `e-sup-${t.agent_id}`, source: 'supervisor', target: t.agent_id, type: 'dotted', data: { color: vis.color } });
      if (rootCauseTitle) {
        e.push({ id: `e-${t.agent_id}-rc`, source: t.agent_id, target: 'root_cause', type: 'solidGlow', data: { color: vis.color } });
      }
    });

    if (rootCauseTitle) {
      n.push({ id: 'root_cause', type: 'rootCause', position: { x: centerX - 150, y: 318 }, data: { label: rootCauseTitle } });
    }

    return { nodes: n, edges: e };
  }, [tasks, findings, rootCauseTitle, selectedAgentId]);

  return (
    <div className="relative h-full w-full flex flex-col">
      <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-700/60 bg-[#0F171E]/95">
        <div className="flex items-center gap-2.5">
          <span className="w-7 h-7 rounded-lg bg-[#E5A36B]/18 border border-[#E5A36B]/45 flex items-center justify-center text-[#E5A36B]">
            <Share2 className="w-4 h-4" />
          </span>
          <h3 className="font-display text-base font-bold text-[#F0F2E9]">Causal Investigation Graph</h3>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="hidden sm:inline text-slate-400">Zoom</span>
          <div className="flex items-center rounded-lg border border-slate-700/70 bg-[#0A0F14]/90 overflow-hidden">
            <button onClick={() => zoomOut()} className="px-2 py-1 text-[#F0F2E9] hover:bg-slate-800"><ZoomOut className="w-3.5 h-3.5" /></button>
            <button onClick={() => zoomIn()} className="px-2 py-1 text-[#F0F2E9] hover:bg-slate-800 border-l border-slate-700/70"><ZoomIn className="w-3.5 h-3.5" /></button>
          </div>
          <button
            onClick={() => fitView({ padding: 0.16 })}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-slate-700/70 bg-[#0A0F14]/90 text-[#F0F2E9] hover:border-[#E5A36B]"
          >
            <Maximize2 className="w-3.5 h-3.5" /> Fit View
          </button>
        </div>
      </div>

      <div className="flex-1 min-h-[395px] causal-grid-bg">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          fitView
          fitViewOptions={{ padding: 0.16 }}
          onNodeClick={(_, node) => {
            if (node.id === 'root_cause') onOpenRootCause?.();
            else if (node.id !== 'supervisor') onSelectAgent(node.id);
          }}
          proOptions={{ hideAttribution: true }}
        />
      </div>
    </div>
  );
}

export function AgentFlowGraph(props: {
  tasks: AgentTask[];
  findings?: AgentFinding[];
  rootCauseTitle?: string;
  selectedAgentId: string | null;
  onSelectAgent: (agentId: string) => void;
  onOpenRootCause?: () => void;
  incidentTitle?: string;
}) {
  return (
    <div className="w-full h-[465px] rounded-2xl overflow-hidden border border-slate-700/60 bg-[#0B1117]/95 shadow-panel">
      <ReactFlowProvider>
        <InnerFlow
          tasks={props.tasks}
          findings={props.findings || []}
          rootCauseTitle={props.rootCauseTitle}
          selectedAgentId={props.selectedAgentId}
          onSelectAgent={props.onSelectAgent}
          onOpenRootCause={props.onOpenRootCause}
        />
      </ReactFlowProvider>
    </div>
  );
}
