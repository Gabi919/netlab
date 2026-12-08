// Animațiile de trafic pentru Ping și Traceroute, desenate pe baza rezultatelor reale ale API-ului.
import type { Device, PingResult, Topology, TracerouteResult } from "../types";
import { Animator, sleep, type PacketKind, type Point } from "./animator";
import { firstStopped, nodeByIp, NODE_H, NODE_W, pathBetween, position } from "./topology";

const SEGMENT_MS = 320;

export class Traffic {
  constructor(
    private animator: Animator,
    private topology: Topology,
  ) {}

  private pos(id: string) {
    const index = this.topology.nodes.findIndex((n) => n.id === id);
    return position(this.topology.nodes[index], index);
  }

  // Segmentul urmează exact muchia React Flow: din dreapta sursei legăturii în stânga țintei.
  private segment(a: string, b: string): { from: Point; to: Point; link?: string } {
    const link = this.topology.links.find((l) => (l.source === a && l.target === b) || (l.source === b && l.target === a));
    const s = this.pos(link?.source ?? a);
    const t = this.pos(link?.target ?? b);
    const out = { x: s.x + NODE_W, y: s.y + NODE_H / 2 };
    const inn = { x: t.x, y: t.y + NODE_H / 2 };
    const forward = !link || link.source === a;
    return forward ? { from: out, to: inn, link: link?.id } : { from: inn, to: out, link: link?.id };
  }

  async travel(path: string[], kind: PacketKind, ms = SEGMENT_MS) {
    for (let i = 0; i < path.length - 1; i++) {
      const { from, to, link } = this.segment(path[i], path[i + 1]);
      await this.animator.fly(from, to, kind, ms, link);
    }
  }

  /** Cereri care pleacă repetat cât timp API-ul lucrează; se opresc la primul nod oprit. */
  async pending(source: string, target: string, devices: Record<string, Device>, isDone: () => boolean) {
    const path = pathBetween(this.topology, source, target);
    if (path.length < 2) return;
    const stopped = firstStopped(this.topology, path, devices);
    const reach = stopped ? path.slice(0, path.indexOf(stopped) + 1) : path;
    while (!isDone()) {
      await this.travel(reach, "request");
      this.animator.mark(stopped ?? target, stopped ? "drop" : "hit", 450);
      await sleep(180);
    }
  }

  /** Răspunsurile reale ale Ping-ului: câte un pachet verde pentru fiecare răspuns primit. */
  async ping(result: PingResult, devices: Record<string, Device>) {
    const path = pathBetween(this.topology, result.source_id, result.target_id);
    if (path.length < 2) return;
    if (result.received === 0) {
      const stopped = firstStopped(this.topology, path, devices);
      this.animator.mark(stopped ?? result.target_id, "drop", 1200);
      return;
    }
    const back = [...path].reverse();
    const replies = Array.from({ length: Math.min(result.received, 4) }, (_, i) =>
      sleep(i * 260).then(() => this.travel(back, "reply")),
    );
    await Promise.all(replies);
    this.animator.mark(result.source_id, "hit", 500);
  }

  /** Traceroute: probe cu TTL crescător; fiecare hop răspunde înapoi spre sursă. */
  async traceroute(result: TracerouteResult, devices: Record<string, Device>) {
    const full = pathBetween(this.topology, result.source_id, result.target_id);
    const containers = full.filter((id) => this.topology.nodes.find((n) => n.id === id)?.type !== "switch").slice(1);
    const stopped = firstStopped(this.topology, full, devices);
    for (const [index, hop] of result.hops.entries()) {
      const node = nodeByIp(this.topology, hop.ip);
      if (node) {
        const sub = pathBetween(this.topology, result.source_id, node.id);
        await this.travel(sub, "request");
        const last = hop.ip === result.target_ip;
        this.animator.mark(node.id, "hit", 400);
        await this.travel([...sub].reverse(), last ? "reply" : "ttl");
      } else {
        // Hop fără răspuns: proba se pierde la primul nod oprit sau la nodul așteptat pe traseu.
        const expected = stopped ?? containers[Math.min(hop.ttl - 1, containers.length - 1)];
        if (expected) {
          const sub = pathBetween(this.topology, result.source_id, expected);
          await this.travel(sub, "lost");
          this.animator.mark(expected, "drop", 800);
        }
        // Dacă toate hop-urile rămase sunt fără răspuns, o singură animație este suficientă.
        if (result.hops.slice(index + 1).every((h) => h.ip === null)) break;
      }
      await sleep(150);
    }
  }
}
