// 2D "PNG-tuber" renderer: four images chosen by mouth and eyes, with a
// small bob and tilt taken from the head rotation.
import type { Frame, PngSlot } from "../protocol";

export class PngView {
  private ctx: CanvasRenderingContext2D;
  private images: Partial<Record<PngSlot, HTMLImageElement>> = {};
  private latest: Frame | null = null;
  private raf = 0;
  private bob = 0;
  threshold = 0.3;

  constructor(private canvas: HTMLCanvasElement) {
    this.ctx = canvas.getContext("2d")!;
    const loop = () => {
      this.draw();
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
  }

  async load(slots: Partial<Record<PngSlot, string>>, threshold: number): Promise<void> {
    this.threshold = threshold;
    const entries = Object.entries(slots) as [PngSlot, string][];
    const loaded = await Promise.all(
      entries.map(
        ([slot, url]) =>
          new Promise<[PngSlot, HTMLImageElement]>((resolve, reject) => {
            const img = new Image();
            img.crossOrigin = "anonymous";
            img.onload = () => resolve([slot, img]);
            img.onerror = () => reject(new Error(`Could not load the ${slot.replace("_", " ")} image.`));
            img.src = url;
          }),
      ),
    );
    this.images = Object.fromEntries(loaded);
  }

  push(f: Frame): void {
    this.latest = f;
  }

  dispose(): void {
    cancelAnimationFrame(this.raf);
  }

  private pick(): HTMLImageElement | undefined {
    const e = this.latest?.expressions ?? {};
    const talking = (e.aa ?? 0) + (e.oh ?? 0) + (e.ou ?? 0) > this.threshold;
    const closed = ((e.blinkLeft ?? 0) + (e.blinkRight ?? 0)) / 2 > 0.6;
    const want: PngSlot = `${talking ? "talk" : "idle"}_${closed ? "closed" : "open"}`;
    const fallbacks: PngSlot[] = [want, talking ? "talk_open" : "idle_open", "idle_open"];
    for (const s of fallbacks) if (this.images[s]) return this.images[s];
    return Object.values(this.images)[0];
  }

  private draw() {
    const { canvas, ctx } = this;
    const dpr = Math.min(window.devicePixelRatio, 2);
    const w = Math.round(canvas.clientWidth * dpr);
    const h = Math.round(canvas.clientHeight * dpr);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.clearRect(0, 0, w, h);
    const img = this.pick();
    if (!img) return;
    const head = this.latest?.bones.head;
    // roll from the head quaternion (z), damped; bob while talking
    const roll = head ? Math.asin(Math.max(-1, Math.min(1, 2 * (head[3] * head[2])))) * 0.6 : 0;
    const talking = (this.latest?.expressions.aa ?? 0) > this.threshold;
    this.bob += ((talking ? 1 : 0) - this.bob) * 0.2;
    const scale = Math.min(w / img.width, h / img.height) * 0.92;
    ctx.save();
    ctx.translate(w / 2, h / 2 + h * 0.04 - this.bob * h * 0.015);
    ctx.rotate(roll);
    ctx.drawImage(img, (-img.width * scale) / 2, (-img.height * scale) / 2, img.width * scale, img.height * scale);
    ctx.restore();
  }
}
