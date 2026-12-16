// three.js + three-vrm renderer for tracking frames.
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils, type VRM } from "@pixiv/three-vrm";
import type { Frame } from "../protocol";

export interface AvatarMeta {
  name: string;
  author: string;
  version: string;
  vrmVersion: "0.x" | "1.0";
  allowedUsers: string;
  commercial: string;
  redistribution: string;
  modification: string;
  licenseUrl: string | null;
  thumbnail: string | null;
}

const ALLOWED: Record<string, string> = {
  onlyAuthor: "Only the author",
  onlySeparatelyLicensedPerson: "People the author licensed",
  everyone: "Everyone",
  OnlyAuthor: "Only the author",
  ExplicitlyLicensedPerson: "People the author licensed",
  Everyone: "Everyone",
};
const COMMERCIAL: Record<string, string> = {
  personalNonProfit: "Personal, non-profit only",
  personalProfit: "Personal, including profit",
  corporation: "Allowed, including companies",
  Disallow: "Not allowed",
  Allow: "Allowed",
};

function readMeta(vrm: VRM): AvatarMeta {
  const m = vrm.meta as any;
  if (m.metaVersion === "0") {
    return {
      name: m.title || "Untitled avatar",
      author: m.author || "Unknown",
      version: m.version || "",
      vrmVersion: "0.x",
      allowedUsers: ALLOWED[m.allowedUserName] ?? m.allowedUserName ?? "Not stated",
      commercial: COMMERCIAL[m.commercialUssageName] ?? m.commercialUssageName ?? "Not stated",
      redistribution: m.licenseName ? `License: ${m.licenseName}` : "Not stated",
      modification: m.licenseName ? `License: ${m.licenseName}` : "Not stated",
      licenseUrl: m.otherLicenseUrl || null,
      thumbnail: m.texture?.image?.src ?? null,
    };
  }
  const yes = (v: unknown) => (v === undefined ? "Not stated" : v ? "Allowed" : "Not allowed");
  const modification: Record<string, string> = {
    prohibited: "Not allowed",
    allowModification: "Allowed",
    allowModificationRedistribution: "Allowed, and may be shared",
  };
  return {
    name: m.name || "Untitled avatar",
    author: (m.authors ?? []).join(", ") || "Unknown",
    version: m.version || "",
    vrmVersion: "1.0",
    allowedUsers: ALLOWED[m.avatarPermission] ?? "Not stated",
    commercial: COMMERCIAL[m.commercialUsage] ?? "Not stated",
    redistribution: yes(m.allowRedistribution),
    modification: modification[m.modification] ?? "Not stated",
    licenseUrl: m.licenseUrl || null,
    thumbnail: m.thumbnailImage?.src ?? null,
  };
}

export type Framing = "bust" | "auto";

export class VrmView {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(30, 1, 0.1, 20);
  private vrm: VRM | null = null;
  private isVRM0 = false;
  private hipsRest = new THREE.Vector3();
  private headY = 1.4;
  private latest: Frame | null = null;
  private prev: Frame | null = null;
  private latestAt = 0;
  private interval = 33;
  private timer = new THREE.Timer();
  private resizeObs: ResizeObserver;
  private disposed = false;
  private loadToken = 0;
  smooth = true;

  constructor(
    private canvas: HTMLCanvasElement,
    private framing: Framing = "bust",
  ) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    const light = new THREE.DirectionalLight(0xffffff, Math.PI);
    light.position.set(1, 1.5, 2);
    this.scene.add(light, new THREE.AmbientLight(0xffffff, 0.6));
    this.resizeObs = new ResizeObserver(() => this.resize());
    this.resizeObs.observe(canvas);
    this.resize();
    this.renderer.setAnimationLoop((t) => this.render(t));
  }

  get loaded(): boolean {
    return this.vrm !== null;
  }

  async load(url: string): Promise<AvatarMeta> {
    const token = ++this.loadToken;
    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    const gltf = await loader.loadAsync(url);
    const vrm = gltf.userData.vrm as VRM | undefined;
    if (!vrm) throw new Error("This file is not a VRM avatar.");
    if (this.disposed || token !== this.loadToken) {
      VRMUtils.deepDispose(gltf.scene);
      return readMeta(vrm);
    }
    VRMUtils.removeUnnecessaryVertices(gltf.scene);
    VRMUtils.combineSkeletons(gltf.scene);
    VRMUtils.rotateVRM0(vrm);
    this.clear();
    this.vrm = vrm;
    this.isVRM0 = vrm.meta?.metaVersion === "0";
    if (vrm.lookAt) vrm.lookAt.autoUpdate = false;
    this.scene.add(vrm.scene);
    this.hipsRest.copy(vrm.humanoid.getNormalizedBoneNode("hips")!.position);
    this.measureHead();
    this.frameCamera();
    return readMeta(vrm);
  }

  clear(): void {
    if (this.vrm) {
      this.scene.remove(this.vrm.scene);
      VRMUtils.deepDispose(this.vrm.scene);
      this.vrm = null;
    }
  }

  push(f: Frame): void {
    const now = performance.now();
    const reframe = this.latest?.profile !== f.profile;
    if (this.latest) {
      this.interval = 0.9 * this.interval + 0.1 * Math.min(Math.max(now - this.latestAt, 8), 100);
      this.prev = this.latest;
    }
    this.latest = f;
    this.latestAt = now;
    if (reframe && this.vrm) this.frameCamera();
  }

  dispose(): void {
    this.disposed = true;
    this.renderer.setAnimationLoop(null);
    this.resizeObs.disconnect();
    this.clear();
    this.renderer.dispose();
  }

  // -- internals ---------------------------------------------------------------
  private resize() {
    const w = this.canvas.clientWidth || 1;
    const h = this.canvas.clientHeight || 1;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  private measureHead() {
    const vrm = this.vrm!;
    vrm.humanoid.resetNormalizedPose();
    vrm.humanoid.update();
    vrm.scene.updateMatrixWorld(true);
    const p = new THREE.Vector3();
    vrm.humanoid.getRawBoneNode("head")?.getWorldPosition(p);
    this.headY = p.y || 1.4;
  }

  private frameCamera() {
    const full = this.framing === "auto" && this.latest?.profile === "full";
    const y = full ? this.headY * 0.55 : this.headY - 0.12;
    const dist = full ? 3.6 : this.framing === "bust" ? 1.15 : 1.4;
    this.camera.position.set(0, y + 0.05, dist);
    this.camera.lookAt(0, y, 0);
  }

  /** Interpolate from the previous frame to the latest over one frame interval. */
  private blended(now: number): Frame | null {
    const latest = this.latest;
    const prev = this.prev;
    if (!latest || !this.smooth || !prev) return latest;
    const a = Math.min(Math.max((now - this.latestAt) / this.interval, 0), 1);
    if (a >= 1) return latest;
    const qa = new THREE.Quaternion();
    const qb = new THREE.Quaternion();
    const bones: Frame["bones"] = {};
    for (const [name, r] of Object.entries(latest.bones)) {
      const p = prev.bones[name];
      if (!p) {
        bones[name] = r;
        continue;
      }
      qa.set(p[0], p[1], p[2], p[3]);
      qb.set(r[0], r[1], r[2], r[3]);
      qa.slerp(qb, a);
      bones[name] = [qa.x, qa.y, qa.z, qa.w];
    }
    const lerp = (x: number, y: number) => x + (y - x) * a;
    const expressions: Frame["expressions"] = {};
    for (const [k, v] of Object.entries(latest.expressions)) expressions[k] = lerp(prev.expressions[k] ?? 0, v);
    return {
      ...latest,
      bones,
      expressions,
      root: latest.root.map((v, i) => lerp(prev.root[i] ?? v, v)) as Frame["root"],
      lookAt: [lerp(prev.lookAt[0], latest.lookAt[0]), lerp(prev.lookAt[1], latest.lookAt[1])],
    };
  }

  private apply(f: Frame) {
    const vrm = this.vrm!;
    const h = vrm.humanoid;
    h.resetNormalizedPose();
    const q = new THREE.Quaternion();
    for (const [name, r] of Object.entries(f.bones)) {
      const node = h.getNormalizedBoneNode(name as any);
      if (!node) continue;
      // VRM 0.x rigs face -Z and are turned by rotateVRM0: conjugate by 180° about Y.
      if (this.isVRM0) q.set(-r[0], r[1], -r[2], r[3]);
      else q.set(r[0], r[1], r[2], r[3]);
      node.quaternion.copy(q);
    }
    const hips = h.getNormalizedBoneNode("hips");
    if (hips) {
      const r = f.profile === "full" ? f.root : [0, 0, 0];
      const s = this.isVRM0 ? -1 : 1;
      hips.position.set(this.hipsRest.x + s * r[0], this.hipsRest.y + r[1], this.hipsRest.z + s * r[2]);
    }
    const em = vrm.expressionManager;
    if (em) {
      em.resetValues();
      for (const [name, v] of Object.entries(f.expressions)) if (em.getExpression(name)) em.setValue(name, v);
    }
    if (vrm.lookAt) {
      vrm.lookAt.yaw = f.lookAt[0];
      vrm.lookAt.pitch = f.lookAt[1];
    }
  }

  private render(time: number) {
    this.timer.update(time);
    const dt = this.timer.getDelta();
    if (this.vrm) {
      const f = this.blended(performance.now());
      if (f) this.apply(f);
      this.vrm.update(dt);
    }
    this.renderer.render(this.scene, this.camera);
  }
}
