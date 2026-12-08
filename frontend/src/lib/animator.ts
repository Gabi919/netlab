// Motor simplu de animație pentru pachetele afișate peste topologie.
// Pachetele se deplasează pe segmente între centrele nodurilor; legăturile parcurse sunt marcate active.

export type PacketKind = "request" | "reply" | "ttl" | "lost";

export interface Point {
  x: number;
  y: number;
}

export interface Packet {
  id: number;
  kind: PacketKind;
  x: number;
  y: number;
}

export interface Marker {
  id: number;
  nodeId: string;
  kind: "drop" | "hit";
}

interface Flight {
  packet: Packet;
  from: Point;
  to: Point;
  start: number;
  duration: number;
  resolve: () => void;
}

type Listener = () => void;

export class Animator {
  packets: Packet[] = [];
  markers: Marker[] = [];
  activeLinks = new Map<string, number>();
  private flights: Flight[] = [];
  private listeners = new Set<Listener>();
  private nextId = 1;
  private frame = 0;
  private version = 0;

  subscribe = (listener: Listener) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getVersion = () => this.version;

  private emit() {
    this.version++;
    this.listeners.forEach((l) => l());
  }

  private tick = (now: number) => {
    const done: Flight[] = [];
    for (const f of this.flights) {
      const p = Math.min(1, (now - f.start) / f.duration);
      const e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      f.packet.x = f.from.x + (f.to.x - f.from.x) * e;
      f.packet.y = f.from.y + (f.to.y - f.from.y) * e;
      if (p >= 1) done.push(f);
    }
    if (done.length) {
      this.flights = this.flights.filter((f) => !done.includes(f));
      const ids = new Set(done.map((f) => f.packet.id));
      this.packets = this.packets.filter((p) => !ids.has(p.id));
      done.forEach((f) => f.resolve());
    }
    this.emit();
    this.frame = this.flights.length ? requestAnimationFrame(this.tick) : 0;
  };

  /** Deplasează un pachet pe un singur segment. */
  fly(from: Point, to: Point, kind: PacketKind, duration: number, link?: string): Promise<void> {
    const packet: Packet = { id: this.nextId++, kind, x: from.x, y: from.y };
    this.packets = [...this.packets, packet];
    if (link) this.activeLinks.set(link, (this.activeLinks.get(link) ?? 0) + 1);
    return new Promise<void>((resolve) => {
      this.flights.push({
        packet,
        from,
        to,
        start: performance.now(),
        duration,
        resolve: () => {
          if (link) {
            const n = (this.activeLinks.get(link) ?? 1) - 1;
            if (n <= 0) this.activeLinks.delete(link);
            else this.activeLinks.set(link, n);
          }
          resolve();
        },
      });
      if (!this.frame) this.frame = requestAnimationFrame(this.tick);
    });
  }

  mark(nodeId: string, kind: Marker["kind"], ms = 700) {
    const marker = { id: this.nextId++, nodeId, kind };
    this.markers = [...this.markers, marker];
    this.emit();
    setTimeout(() => {
      this.markers = this.markers.filter((m) => m.id !== marker.id);
      this.emit();
    }, ms);
  }
}

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
