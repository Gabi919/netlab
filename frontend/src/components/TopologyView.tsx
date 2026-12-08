import { useMemo, useSyncExternalStore } from "react";
import {
  Background,
  Handle,
  Position,
  ReactFlow,
  ViewportPortal,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import type { Device, Topology, TopologyNode } from "../types";
import type { Animator } from "../lib/animator";
import { ip, isRunning, NODE_H, NODE_W, position, subnetLabel } from "../lib/topology";

type DeviceNodeData = {
  node: TopologyNode;
  lines: string[];
  running: boolean;
  known: boolean;
  selected: boolean;
  reachability?: string;
};

const TYPE_LABEL: Record<string, string> = { client: "PC", router: "Router", server: "Server", switch: "Switch" };

function DeviceNode({ data }: NodeProps<Node<DeviceNodeData>>) {
  const { node, lines, running, known, selected, reachability } = data;
  const sw = node.type === "switch";
  const state = !known ? "unknown" : running ? "up" : "down";
  return (
    <div
      className={`dev ${sw ? "dev-switch" : ""} ${selected ? "dev-selected" : ""}`}
      style={{ width: NODE_W, height: NODE_H }}
      title={`${node.label} · ${TYPE_LABEL[node.type]}`}
    >
      <Handle type="target" position={Position.Left} className="handle" isConnectable={false} />
      <div className="dev-head">
        <span className="dev-label">{node.label}</span>
        <span className={`dot dot-${state}`} aria-label={state === "up" ? "rulează" : state === "down" ? "oprit" : "necunoscut"} />
      </div>
      <div className="dev-type">
        {TYPE_LABEL[node.type]}
        {reachability === "unreachable" && <span className="dev-unreach"> · inaccesibil</span>}
      </div>
      {lines.map((line) => (
        <div key={line} className="dev-ip">
          {line}
        </div>
      ))}
      <Handle type="source" position={Position.Right} className="handle" isConnectable={false} />
    </div>
  );
}

const nodeTypes = { device: DeviceNode };

function PacketLayer({ animator, topology }: { animator: Animator; topology: Topology }) {
  useSyncExternalStore(animator.subscribe, animator.getVersion);
  // Zonele LAN: dreptunghiul care cuprinde nodurile fiecărei subrețele.
  const zones = topology.subnets.map((subnet) => {
    const boxes = topology.nodes
      .map((n, i) => ({ n, p: position(n, i) }))
      // Routerul stă la granița dintre LAN-uri, deci nu intră în nicio zonă.
      .filter(({ n }) => n.type !== "router" && (n.network === subnet.id || n.interfaces.some((i) => i.network === subnet.id)));
    if (!boxes.length) return null;
    const x = Math.min(...boxes.map((b) => b.p.x)) - 24;
    const y = Math.min(...boxes.map((b) => b.p.y)) - 34;
    const w = Math.max(...boxes.map((b) => b.p.x)) + NODE_W + 24 - x;
    const h = Math.max(...boxes.map((b) => b.p.y)) + NODE_H + 24 - y;
    return (
      <div key={subnet.id} className="zone" style={{ transform: `translate(${x}px, ${y}px)`, width: w, height: h }}>
        <span>
          {subnet.id.replace(/^lan_/i, "LAN ").replace(/ (\w)$/, (_, c: string) => " " + c.toUpperCase())} · {subnet.cidr}
        </span>
      </div>
    );
  });
  return (
    <ViewportPortal>
      {zones}
      {animator.packets.map((p) => (
        <div key={p.id} className={`packet packet-${p.kind}`} style={{ transform: `translate(${p.x - 7}px, ${p.y - 7}px)` }} />
      ))}
      {animator.markers.map((m) => {
        const index = topology.nodes.findIndex((n) => n.id === m.nodeId);
        if (index < 0) return null;
        const pos = position(topology.nodes[index], index);
        return (
          <div
            key={m.id}
            className={`marker marker-${m.kind}`}
            style={{ transform: `translate(${pos.x + NODE_W / 2 - 11}px, ${pos.y - 26}px)` }}
          >
            {m.kind === "drop" ? "✕" : ""}
          </div>
        );
      })}
    </ViewportPortal>
  );
}

interface Props {
  topology: Topology;
  devices: Record<string, Device>;
  selected: string | null;
  onSelect: (id: string) => void;
  animator: Animator;
}

export function TopologyView({ topology, devices, selected, onSelect, animator }: Props) {
  useSyncExternalStore(animator.subscribe, animator.getVersion);
  const known = Object.keys(devices).length > 0;

  const nodes = useMemo<Node<DeviceNodeData>[]>(
    () =>
      topology.nodes.map((node, index) => ({
        id: node.id,
        type: "device",
        position: position(node, index),
        draggable: false,
        data: {
          node,
          lines: node.type === "switch" ? [subnetLabel(topology, node)] : node.interfaces.map((i) => ip(i.address)),
          running: isRunning(node, devices),
          known,
          selected: node.id === selected,
          reachability: devices[node.id]?.reachability,
        },
      })),
    [topology, devices, selected, known],
  );

  const active = animator.activeLinks;
  const edges = useMemo<Edge[]>(
    () =>
      topology.links.map((l) => ({
        id: l.id,
        source: l.source,
        target: l.target,
        type: "straight",
        animated: active.has(l.id),
        className: active.has(l.id) ? "edge-active" : "",
        selectable: false,
      })),
    // activeLinks se schimbă prin animator; versiunea re-randează componenta.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [topology, active.size, [...active.keys()].join()],
  );

  return (
    <div className="topology">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodeClick={(_, n) => onSelect(n.id)}
        fitView
        fitViewOptions={{ padding: 0.3 }}
        nodesConnectable={false}
        nodesDraggable={false}
        elementsSelectable={false}
        zoomOnScroll={false}
        panOnScroll={false}
        preventScrolling={false}
        minZoom={0.4}
        maxZoom={1.6}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={24} size={1} />
        <PacketLayer animator={animator} topology={topology} />
      </ReactFlow>
    </div>
  );
}
