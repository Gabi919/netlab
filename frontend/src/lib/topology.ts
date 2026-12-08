import type { Device, Topology, TopologyNode } from "../types";

export const ip = (address: string) => address.split("/")[0];

// Poziții fixe pentru topologia din manifest; nodurile necunoscute primesc o poziție de rezervă.
const LAYOUT: Record<string, { x: number; y: number }> = {
  pc1: { x: 0, y: 0 },
  pc2: { x: 0, y: 200 },
  sw1: { x: 190, y: 100 },
  r1: { x: 380, y: 100 },
  sw2: { x: 570, y: 100 },
  srv1: { x: 760, y: 100 },
};

export const NODE_W = 110;
export const NODE_H = 64;

export function position(node: TopologyNode, index: number) {
  return LAYOUT[node.id] ?? { x: (index % 4) * 190, y: 320 + Math.floor(index / 4) * 120 };
}

export function center(node: TopologyNode, index: number) {
  const p = position(node, index);
  return { x: p.x + NODE_W / 2, y: p.y + NODE_H / 2 };
}

export function isContainer(node: TopologyNode) {
  return node.type !== "switch";
}

export function isRunning(node: TopologyNode, devices: Record<string, Device>) {
  if (!isContainer(node)) return devices[node.id]?.network_state !== "missing";
  return devices[node.id]?.container_state === "running";
}

// Cel mai scurt drum pe legăturile din manifest (PC1 → SW1 → R1 → SW2 → SRV1).
export function pathBetween(topology: Topology, from: string, to: string): string[] {
  const adj = new Map<string, string[]>();
  for (const l of topology.links) {
    adj.set(l.source, [...(adj.get(l.source) ?? []), l.target]);
    adj.set(l.target, [...(adj.get(l.target) ?? []), l.source]);
  }
  const prev = new Map<string, string | null>([[from, null]]);
  const queue = [from];
  while (queue.length) {
    const cur = queue.shift()!;
    if (cur === to) break;
    for (const next of adj.get(cur) ?? []) {
      if (!prev.has(next)) {
        prev.set(next, cur);
        queue.push(next);
      }
    }
  }
  if (!prev.has(to)) return [];
  const path: string[] = [];
  for (let cur: string | null = to; cur; cur = prev.get(cur) ?? null) path.unshift(cur);
  return path;
}

export function linkId(topology: Topology, a: string, b: string) {
  return topology.links.find((l) => (l.source === a && l.target === b) || (l.source === b && l.target === a))?.id;
}

// IP-ul destinației: interfața din aceeași subrețea cu sursa, altfel prima interfață.
export function targetIp(topology: Topology, sourceId: string, targetId: string): string | null {
  const source = topology.nodes.find((n) => n.id === sourceId);
  const target = topology.nodes.find((n) => n.id === targetId);
  if (!target || !target.interfaces.length) return null;
  const nets = new Set(source?.interfaces.map((i) => i.network));
  const same = target.interfaces.find((i) => nets.has(i.network));
  return ip((same ?? target.interfaces[0]).address);
}

export function nodeByIp(topology: Topology, address: string | null) {
  if (!address) return undefined;
  return topology.nodes.find((n) => n.interfaces.some((i) => ip(i.address) === address));
}

export function subnetLabel(topology: Topology, node: TopologyNode) {
  const subnet = topology.subnets.find((s) => s.id === node.network);
  return subnet?.cidr ?? node.network ?? "";
}

// Primul nod oprit pe drum (fără sursă); acolo se oprește animația pachetului.
export function firstStopped(topology: Topology, path: string[], devices: Record<string, Device>) {
  for (const id of path.slice(1)) {
    const node = topology.nodes.find((n) => n.id === id);
    if (node && !isRunning(node, devices)) return id;
  }
  return null;
}
