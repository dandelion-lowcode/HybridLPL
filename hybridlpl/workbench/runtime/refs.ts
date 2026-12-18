/**
 * Values of non-containment references in semantic objects (`SemanticObject.refs`).
 *
 * A single-valued reference stores one target id (`string`), as before multi-valued references were
 * supported; a multi-valued reference (upper bound `*` or > 1) stores the list of target ids
 * (`string[]`, in insertion order, without duplicates). An absent key, `""`, and `[]` all mean "no
 * target". Readers go through `refTargets`, which accepts either form, so objects written by older
 * code (a single id for a multi-valued reference) remain readable. Mirrors `SemObj.refs : RefId →
 * List Nat` of the reference semantics.
 */
import type { ClassDef, RefDef } from "./types.js";

export type RefValue = string | string[];

/** Target ids stored in a reference value, whatever its form. */
export function refTargets(value: RefValue | null | undefined): string[] {
  if (value === undefined || value === null) return [];
  if (Array.isArray(value)) return value.filter((v): v is string => typeof v === "string" && v.length > 0);
  return value.length > 0 ? [value] : [];
}

/** Whether a reference with this upper bound is multi-valued (`*`, -1, or a number > 1). */
export function isManyUpper(upper: number | string | null | undefined): boolean {
  if (upper === "*") return true;
  if (upper === undefined || upper === null || upper === "") return false;
  const n = Number(upper);
  return n === -1 || n > 1;
}

/** Canonical value for a list of targets: a list for multi-valued references, one id otherwise. */
export function toRefValue(targets: string[], many: boolean): RefValue | undefined {
  if (targets.length === 0) return undefined;
  return many ? [...targets] : targets[0];
}

/** Value after connecting `targetId`: appended on a multi-valued reference, replacing on a single-valued one. */
export function connectTarget(current: RefValue | null | undefined, targetId: string, many: boolean): RefValue {
  if (!many) return targetId;
  const cur = refTargets(current);
  return cur.includes(targetId) ? cur : [...cur, targetId];
}

/** Value after disconnecting `targetId` (undefined when no target is left). */
export function disconnectTarget(
  current: RefValue | null | undefined,
  targetId: string,
  many: boolean
): RefValue | undefined {
  return toRefValue(refTargets(current).filter((t) => t !== targetId), many);
}

/** Copy of `refs` with `name` set to `value` (the key is dropped when the value is undefined). */
export function withRef<T extends RefValue | undefined>(
  refs: Record<string, T>,
  name: string,
  value: RefValue | undefined
): Record<string, T> {
  const out = { ...refs };
  if (value === undefined) delete out[name];
  else out[name] = value as T;
  return out;
}

/** Reference `refName` of `className`, declared by the class or inherited from a supertype. */
export function findReferenceDef(
  classes: Map<string, ClassDef>,
  className: string,
  refName: string,
  seen: Set<string> = new Set()
): RefDef | undefined {
  if (seen.has(className)) return undefined;
  seen.add(className);
  const cdef = classes.get(className);
  const own = (cdef?.references ?? []).find((r) => r.name === refName);
  if (own) return own;
  for (const sup of cdef?.supertypes ?? []) {
    const hit = findReferenceDef(classes, sup, refName, seen);
    if (hit) return hit;
  }
  return undefined;
}
