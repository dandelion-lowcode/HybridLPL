/**
 * Authoritative ecore.js EObject semantic store for V10 workbench sessions.
 * Uses real EPackage, EClass, EReference containment, and XMI serialization.
 */

import Ecore from "ecore/dist/ecore.xmi.js";
import { type RefValue, refTargets } from "./refs.js";
import type {
  AbstractModel,
  EcoreClassifierLike,
  EcoreFeatureLike,
  EcoreListLike,
  EcoreObjectLike,
  EcorePackageLike,
  EcoreResourceLike,
  EcoreResourceSetLike,
} from "./types.js";

export interface SemanticObjectDTO {
  id: string;
  className: string;
  origin: "graphical" | "textual";
  ownerId?: string;
  containmentFeature?: string;
  attrs: Record<string, unknown>;
  /** Non-containment references: one id (single-valued) or a list of ids (multi-valued); see refs.ts. */
  refs: Record<string, RefValue>;
}

function getAllFeatures(ec: EcoreClassifierLike): EcoreFeatureLike[] {
  // ecore.js derives eAllStructuralFeatures as a plain array (own and inherited features); an EList
  // is accepted too. Only without either are the class's own features used.
  const all = ec.get("eAllStructuralFeatures") as unknown;
  if (Array.isArray(all)) return all as EcoreFeatureLike[];
  if (all && typeof (all as EcoreListLike<EcoreFeatureLike>).array === "function") {
    return (all as EcoreListLike<EcoreFeatureLike>).array();
  }
  return ec.get("eStructuralFeatures").array();
}

/** Multi-valued structural feature: upper bound -1 (`*`) or greater than 1. */
function isManyFeature(sf: EcoreFeatureLike): boolean {
  const ub = Number(sf.get("upperBound") ?? 1);
  return ub === -1 || ub > 1;
}

function isNonContainmentReference(sf: EcoreFeatureLike): boolean {
  return sf.eClass === Ecore.EReference && !sf.get("containment");
}

function isSubtypeOf(sub: EcoreClassifierLike, sup: EcoreClassifierLike | null | undefined): boolean {
  if (!sup) return false;
  if (sub === sup) return true;
  const supers = sub.get("eSuperTypes");
  if (!supers || typeof supers.array !== "function") return false;
  for (const s of supers.array()) {
    if (isSubtypeOf(s, sup)) return true;
  }
  return false;
}

export class EcoreSessionStore {
  public rs: EcoreResourceSetLike;
  public pkg: EcorePackageLike;
  public res: EcoreResourceLike;
  public root: EcoreObjectLike;
  public eobjectsById: Map<string, EcoreObjectLike> = new Map();
  private idByEObject: Map<EcoreObjectLike, string> = new Map();
  private originById: Map<string, "graphical" | "textual"> = new Map();
  private ownerById: Map<string, string | undefined> = new Map();
  private classesByName: Map<string, EcoreClassifierLike> = new Map();
  private seq = 0;

  constructor(
    abstractModel: AbstractModel,
    sessionUri = "session://model.xmi",
    existingPkg?: EcorePackageLike,
    existingRs?: EcoreResourceSetLike
  ) {
    this.rs = existingRs ?? (Ecore.ResourceSet.create() as EcoreResourceSetLike);
    if (existingPkg) {
      this.pkg = existingPkg;
      for (const clf of existingPkg.get("eClassifiers").array()) {
        if (clf.eClass === Ecore.EClass) {
          this.classesByName.set(clf.get("name"), clf);
        }
      }
      Ecore.EPackage.Registry.register(this.pkg);
      this.res = this.rs.create({ uri: sessionUri });
      const rootCls = this.classesByName.get(abstractModel.session_class);
      if (!rootCls) throw new Error(`Session EClass '${abstractModel.session_class}' not found`);
      this.root = rootCls.create();
      this.res.get("contents").add(this.root);
      this.registerObject("__root__", this.root, "graphical", undefined);
      return;
    }

    this.pkg = Ecore.EPackage.create({
      name: abstractModel.name || "Domain",
      nsURI: `https://hlpl.org/runtime/${abstractModel.name || "Domain"}`,
      nsPrefix: "dom",
    }) as EcorePackageLike;

    for (const cdef of abstractModel.classes ?? []) {
      const ec = Ecore.EClass.create({ name: cdef.name }) as EcoreClassifierLike;
      for (const a of cdef.attributes ?? []) {
        const etype =
          a.type === "Int" ? Ecore.EInt : a.type === "Boolean" ? Ecore.EBoolean : Ecore.EString;
        ec.get("eStructuralFeatures").add(
          Ecore.EAttribute.create({ name: a.name, eType: etype }) as unknown as EcoreFeatureLike
        );
      }
      this.pkg.get("eClassifiers").add(ec);
      this.classesByName.set(cdef.name, ec);
    }

    for (const cdef of abstractModel.classes ?? []) {
      const ec = this.classesByName.get(cdef.name);
      if (!ec) continue;
      for (const supName of cdef.supertypes ?? []) {
        const supCls = this.classesByName.get(supName);
        if (supCls) ec.get("eSuperTypes").add(supCls);
      }
      for (const r of cdef.references ?? []) {
        const tgt = this.classesByName.get(r.target);
        if (!tgt) continue;
        ec.get("eStructuralFeatures").add(
          Ecore.EReference.create({
            name: r.name,
            eType: tgt,
            containment: Boolean(r.containment),
            lowerBound: Number(r.lower ?? 0),
            upperBound: r.upper === "*" ? -1 : Number(r.upper ?? 1),
          }) as unknown as EcoreFeatureLike
        );
      }
    }

    Ecore.EPackage.Registry.register(this.pkg);
    this.res = this.rs.create({ uri: sessionUri });
    const rootCls = this.classesByName.get(abstractModel.session_class);
    if (!rootCls) throw new Error(`Session EClass '${abstractModel.session_class}' not found`);
    this.root = rootCls.create();
    this.res.get("contents").add(this.root);
    this.registerObject("__root__", this.root, "graphical", undefined);
  }

  public static fromProductEcoreXmi(
    ecoreXmi: string,
    rootClassName: string,
    sessionUri = "session://model.xmi"
  ): EcoreSessionStore {
    const rs = Ecore.ResourceSet.create() as EcoreResourceSetLike;
    const pkgRes = rs.create({ uri: "product.ecore" });
    pkgRes.parse(ecoreXmi, Ecore.XMI);
    const pkg = pkgRes.get("contents").array()[0] as EcorePackageLike;
    return new EcoreSessionStore({ session_class: rootClassName, classes: [] }, sessionUri, pkg, rs);
  }

  private nextId(prefix = "obj"): string {
    this.seq += 1;
    return `${prefix}_${this.seq}`;
  }

  private registerObject(
    id: string,
    eo: EcoreObjectLike,
    origin: "graphical" | "textual",
    ownerId?: string
  ): void {
    this.eobjectsById.set(id, eo);
    this.idByEObject.set(eo, id);
    this.originById.set(id, origin);
    this.ownerById.set(id, ownerId);
  }

  public createObject(
    className: string,
    attrs: Record<string, unknown> = {},
    refs: Record<string, RefValue> = {},
    options: {
      id?: string;
      origin?: "graphical" | "textual";
      ownerId?: string;
      containmentFeature?: string;
    } = {}
  ): string {
    const ec = this.classesByName.get(className);
    if (!ec) throw new Error(`Unknown EClass '${className}'`);
    const id = options.id ?? this.nextId(className.toLowerCase());
    const eo = ec.create();
    for (const [k, v] of Object.entries(attrs)) {
      if (v !== undefined && v !== null) eo.set(k, v);
    }
    const ownerEo = options.ownerId ? this.eobjectsById.get(options.ownerId) : this.root;
    if (!ownerEo) throw new Error(`Owner '${options.ownerId}' not found`);
    const cref = getAllFeatures(ownerEo.eClass).find(
      (sf) =>
        sf.eClass === Ecore.EReference &&
        Boolean(sf.get("containment")) &&
        isSubtypeOf(ec, sf.get("eType")) &&
        (!options.containmentFeature || sf.get("name") === options.containmentFeature)
    );
    if (!cref) {
      throw new Error(`No containment reference for '${className}' on owner`);
    }
    const fname = cref.get("name");
    if (Number(cref.get("upperBound") ?? 1) === 1) {
      ownerEo.set(fname, eo);
    } else {
      (ownerEo.get(fname) as EcoreListLike).add(eo);
    }
    for (const [rname, value] of Object.entries(refs)) this.assignReference(eo, rname, value);
    this.registerObject(id, eo, options.origin ?? "graphical", options.ownerId);
    return id;
  }

  private referenceFeature(eo: EcoreObjectLike, refName: string): EcoreFeatureLike | undefined {
    return getAllFeatures(eo.eClass).find((sf) => isNonContainmentReference(sf) && sf.get("name") === refName);
  }

  /**
   * Set a non-containment reference to the given targets (ids not in the store are skipped). A
   * multi-valued reference keeps its EList and receives the targets in order; a single-valued one
   * receives the first target (or is unset). Unchanged values are not rewritten.
   */
  private assignReference(eo: EcoreObjectLike, refName: string, value: RefValue | null | undefined): void {
    const sf = this.referenceFeature(eo, refName);
    if (!sf) return;
    const targets = refTargets(value)
      .map((tid) => this.eobjectsById.get(tid))
      .filter((t): t is EcoreObjectLike => Boolean(t));
    if (isManyFeature(sf)) {
      const lst = eo.get(refName) as EcoreListLike;
      const cur = lst.array();
      if (cur.length === targets.length && cur.every((t, i) => t === targets[i])) return;
      lst.clear();
      for (const t of targets) lst.add(t);
    } else {
      const next = targets[0] ?? null;
      if ((eo.get(refName) ?? null) !== next) eo.set(refName, next);
    }
  }

  /** Whether `className.refName` is a multi-valued non-containment reference (undefined if no such reference). */
  public isManyReference(className: string, refName: string): boolean | undefined {
    const ec = this.classesByName.get(className);
    if (!ec) return undefined;
    const sf = getAllFeatures(ec).find((f) => isNonContainmentReference(f) && f.get("name") === refName);
    return sf ? isManyFeature(sf) : undefined;
  }

  /** Target ids stored in `id.refName`, in order. */
  public getReferenceTargets(id: string, refName: string): string[] {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    const sf = this.referenceFeature(eo, refName);
    if (!sf) return [];
    const raw = eo.get(refName);
    const tgts = isManyFeature(sf) ? (raw as EcoreListLike).array() : raw ? [raw as EcoreObjectLike] : [];
    return tgts.map((t) => this.idByEObject.get(t)).filter((t): t is string => Boolean(t));
  }

  /** Replace all targets of `id.refName`. */
  public setReferenceTargets(id: string, refName: string, targetIds: string[]): void {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    if (!this.referenceFeature(eo, refName)) throw new Error(`No reference '${refName}' on '${id}'`);
    for (const tid of targetIds) {
      if (!this.eobjectsById.has(tid)) throw new Error(`Target '${tid}' not found`);
    }
    this.assignReference(eo, refName, targetIds);
  }

  /** Connect: add a target to a multi-valued reference (no duplicate), replace it on a single-valued one. */
  public addReferenceTarget(id: string, refName: string, targetId: string): void {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    const sf = this.referenceFeature(eo, refName);
    if (!sf) throw new Error(`No reference '${refName}' on '${id}'`);
    if (!this.eobjectsById.has(targetId)) throw new Error(`Target '${targetId}' not found`);
    const cur = this.getReferenceTargets(id, refName);
    if (!isManyFeature(sf)) this.assignReference(eo, refName, targetId);
    else if (!cur.includes(targetId)) this.assignReference(eo, refName, [...cur, targetId]);
  }

  /** Disconnect: remove a target from the reference (no effect if it is not stored). */
  public removeReferenceTarget(id: string, refName: string, targetId: string): void {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    if (!this.referenceFeature(eo, refName)) throw new Error(`No reference '${refName}' on '${id}'`);
    const cur = this.getReferenceTargets(id, refName);
    if (cur.includes(targetId)) this.assignReference(eo, refName, cur.filter((t) => t !== targetId));
  }

  public updateAttribute(id: string, attrName: string, value: unknown): void {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    eo.set(attrName, value);
  }

  public setReference(id: string, refName: string, targetId: string | null): void {
    const eo = this.eobjectsById.get(id);
    if (!eo) throw new Error(`Object '${id}' not found`);
    if (targetId === null) {
      if (this.referenceFeature(eo, refName)) this.assignReference(eo, refName, null);
      else eo.set(refName, null);
      return;
    }
    const tgt = this.eobjectsById.get(targetId);
    if (!tgt) throw new Error(`Target '${targetId}' not found`);
    if (this.referenceFeature(eo, refName)) this.assignReference(eo, refName, targetId);
    else eo.set(refName, tgt);
  }

  public deleteObject(id: string): void {
    const eo = this.eobjectsById.get(id);
    if (!eo || id === "__root__") return;
    for (const [otherId, otherEo] of this.eobjectsById.entries()) {
      if (otherId === id) continue;
      for (const sf of getAllFeatures(otherEo.eClass)) {
        if (isNonContainmentReference(sf)) {
          const rname = sf.get("name");
          if (!isManyFeature(sf)) {
            if (otherEo.get(rname) === eo) otherEo.set(rname, null);
          } else {
            const lst = otherEo.get(rname) as EcoreListLike | null;
            if (lst && lst.contains(eo)) lst.remove(eo);
          }
        }
      }
    }
    const cont = eo.eContainer;
    const cf = eo.eContainingFeature;
    if (cont && cf) {
      const fname = cf.get("name");
      if (Number(cf.get("upperBound") ?? 1) === 1) {
        cont.set(fname, null);
      } else {
        (cont.get(fname) as EcoreListLike).remove(eo);
      }
    }
    this.eobjectsById.delete(id);
    this.idByEObject.delete(eo);
    this.originById.delete(id);
    this.ownerById.delete(id);
  }

  public toDtos(): SemanticObjectDTO[] {
    const out: SemanticObjectDTO[] = [];
    for (const [id, eo] of this.eobjectsById.entries()) {
      if (id === "__root__") continue;
      const attrs: Record<string, unknown> = {};
      const refs: Record<string, RefValue> = {};
      for (const sf of getAllFeatures(eo.eClass)) {
        const fname = sf.get("name");
        if (sf.eClass === Ecore.EAttribute) {
          const v = eo.get(fname);
          if (v !== undefined && v !== null) attrs[fname] = v;
        } else if (isNonContainmentReference(sf)) {
          if (isManyFeature(sf)) {
            const lst = eo.get(fname) as EcoreListLike | null;
            const ids = (lst ? lst.array() : [])
              .map((t) => this.idByEObject.get(t))
              .filter((t): t is string => Boolean(t));
            if (ids.length > 0) refs[fname] = ids;
          } else {
            const tgt = eo.get(fname) as EcoreObjectLike | null;
            if (tgt) {
              const tid = this.idByEObject.get(tgt);
              if (tid) refs[fname] = tid;
            }
          }
        }
      }
      const cf = eo.eContainingFeature;
      out.push({
        id,
        className: eo.eClass.get("name"),
        origin: this.originById.get(id) ?? "graphical",
        ownerId: this.ownerById.get(id),
        containmentFeature: cf ? cf.get("name") : undefined,
        attrs,
        refs,
      });
    }
    return out;
  }

  public syncFromObjects(objects: SemanticObjectDTO[]): void {
    // models are forests: drop the other top-level objects, keep the session object
    const contents = this.res.get("contents") as EcoreListLike;
    for (const top of contents.array()) if (top !== this.root) contents.remove(top);
    for (const sf of getAllFeatures(this.root.eClass)) {
      if (sf.eClass === Ecore.EReference && sf.get("containment")) {
        if (Number(sf.get("upperBound") ?? 1) === 1) {
          this.root.set(sf.get("name"), null);
        } else {
          (this.root.get(sf.get("name")) as EcoreListLike).clear();
        }
      }
    }
    this.eobjectsById.clear();
    this.idByEObject.clear();
    this.originById.clear();
    this.ownerById.clear();
    this.registerObject("__root__", this.root, "graphical", undefined);

    const pending: Array<{ eo: EcoreObjectLike; dto: SemanticObjectDTO }> = [];
    for (const dto of objects) {
      const ec = this.classesByName.get(dto.className);
      if (!ec) continue;
      const eo = ec.create();
      for (const [k, v] of Object.entries(dto.attrs ?? {})) {
        if (v !== undefined && v !== null) eo.set(k, v);
      }
      this.registerObject(dto.id, eo, dto.origin ?? "graphical", dto.ownerId);
      pending.push({ eo, dto });
    }
    for (const { eo, dto } of pending) {
      const ownerEo = dto.ownerId ? this.eobjectsById.get(dto.ownerId) : this.root;
      if (ownerEo) {
        const cref = getAllFeatures(ownerEo.eClass).find(
          (sf) =>
            sf.eClass === Ecore.EReference &&
            Boolean(sf.get("containment")) &&
            isSubtypeOf(eo.eClass, sf.get("eType")) &&
            (!dto.containmentFeature || sf.get("name") === dto.containmentFeature)
        );
        if (cref) {
          const fname = cref.get("name");
          if (Number(cref.get("upperBound") ?? 1) === 1) ownerEo.set(fname, eo);
          else (ownerEo.get(fname) as EcoreListLike).add(eo);
        } else if (!dto.ownerId) {
          contents.add(eo); // no containment of the session object holds it: a top-level object
        }
      }
      for (const [rname, value] of Object.entries(dto.refs ?? {})) this.assignReference(eo, rname, value);
    }
  }

  public toXmi(): string {
    return this.res.to(Ecore.XMI, true);
  }

  public loadXmi(xmiText: string): void {
    this.res.get("contents").clear();
    this.res.parse(xmiText, Ecore.XMI);
    const roots = this.res.get("contents").array();
    if (roots.length > 0) {
      this.root = roots[0];
      this.eobjectsById.clear();
      this.idByEObject.clear();
      this.originById.clear();
      this.ownerById.clear();
      this.registerObject("__root__", this.root, "graphical", undefined);

      const walk = (parent: EcoreObjectLike, parentId?: string) => {
        for (const sf of getAllFeatures(parent.eClass)) {
          if (sf.eClass === Ecore.EReference && sf.get("containment")) {
            const fname = sf.get("name");
            if (Number(sf.get("upperBound") ?? 1) === 1) {
              const child = parent.get(fname) as EcoreObjectLike | null;
              if (child) {
                const cid = this.nextId(child.eClass.get("name").toLowerCase());
                this.registerObject(cid, child, "graphical", parentId);
                walk(child, cid);
              }
            } else {
              for (const child of (parent.get(fname) as EcoreListLike).array()) {
                const cid = this.nextId(child.eClass.get("name").toLowerCase());
                this.registerObject(cid, child, "graphical", parentId);
                walk(child, cid);
              }
            }
          }
        }
      };
      walk(this.root, undefined);
      for (const top of roots.slice(1)) {  // further top-level objects of the forest
        const tid = this.nextId(top.eClass.get("name").toLowerCase());
        this.registerObject(tid, top, "graphical", undefined);
        walk(top, tid);
      }
    }
  }

  /**
   * Atomically reconcile the Ecore resource graph against candidateObjects.
   * Rolls back to the pre-transaction XMI snapshot if any step fails.
   */
  public applyCandidateDiff(candidateObjects: SemanticObjectDTO[]): void {
    const snapXmi = this.toXmi();
    const snapSeq = this.seq;
    const snapOrigins = new Map(this.originById);
    const snapOwners = new Map(this.ownerById);

    try {
      const nextById = new Map<string, SemanticObjectDTO>();
      for (const c of candidateObjects) nextById.set(c.id, c);

      for (const id of [...this.eobjectsById.keys()]) {
        if (id !== "__root__" && !nextById.has(id)) {
          this.deleteObject(id);
        }
      }

      for (const c of candidateObjects) {
        if (!this.eobjectsById.has(c.id)) {
          this.createObject(c.className, c.attrs, {}, {
            id: c.id,
            origin: c.origin,
            ownerId: c.ownerId,
            containmentFeature: c.containmentFeature,
          });
        }
      }

      for (const c of candidateObjects) {
        const eo = this.eobjectsById.get(c.id);
        if (!eo) continue;
        for (const sf of getAllFeatures(eo.eClass)) {
          const fname = sf.get("name");
          if (sf.eClass === Ecore.EAttribute) {
            const nextVal = c.attrs[fname];
            if (nextVal === undefined) {
              if (eo.get(fname) !== undefined && eo.get(fname) !== null) {
                if (typeof (eo as unknown as { unset?: (k: string) => void }).unset === "function") {
                  (eo as unknown as { unset: (k: string) => void }).unset(fname);
                } else {
                  eo.set(fname, null);
                }
              }
            } else if (eo.get(fname) !== nextVal) {
              eo.set(fname, nextVal);
            }
          } else if (isNonContainmentReference(sf)) {
            this.assignReference(eo, fname, c.refs[fname]);
          }
        }
        this.originById.set(c.id, c.origin);
        this.ownerById.set(c.id, c.ownerId);
      }
    } catch (err) {
      this.loadXmi(snapXmi);
      this.seq = snapSeq;
      this.originById.clear();
      for (const [k, v] of snapOrigins) this.originById.set(k, v);
      this.ownerById.clear();
      for (const [k, v] of snapOwners) this.ownerById.set(k, v);
      throw err;
    }
  }
}
