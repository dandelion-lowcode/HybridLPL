/**
 * Class conformance for the runtime: an object of class `sub` is an instance of class `sup` when
 * `sub` is `sup` or one of its (transitive) subclasses. Mirrors `AbstractSyntax.conforms` of the
 * reference semantics; candidate targets of a reference include objects of subclasses.
 */
export interface ClassHierarchyEntry {
  supertypes?: string[];
}

export function conformsTo(
  classes: Map<string, ClassHierarchyEntry>,
  sub: string,
  sup: string,
  seen: Set<string> = new Set()
): boolean {
  if (sub === sup) return true;
  if (seen.has(sub)) return false;
  seen.add(sub);
  for (const parent of classes.get(sub)?.supertypes ?? []) {
    if (conformsTo(classes, parent, sup, seen)) return true;
  }
  return false;
}
