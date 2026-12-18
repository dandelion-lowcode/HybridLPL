/**
 * Generic abstract-syntax semantic-store validator (V10 Ecore reflection + inheritance).
 * Validates against live ecore.js EPackage/EClass/EStructuralFeature metadata.
 */

import Ecore from "ecore/dist/ecore.xmi.js";
import { conformsTo } from "./conformance.js";
import { type RefValue, isManyUpper, refTargets } from "./refs.js";
import type { EcoreSessionStore, SemanticObjectDTO } from "./ecore_store.js";
import type {
  AbstractModel,
  AttrDef,
  ClassDef,
  EcoreClassifierLike,
  EcoreFeatureLike,
  EcoreListLike,
  InvariantDef,
  RefDef,
  TextualModel,
} from "./types.js";

export interface ValidationResult {
  valid: boolean;
  errors: string[];
}

export interface StoreObjectInput {
  id: string;
  className: string;
  origin: string;
  ownerId?: string;
  attrs: Record<string, unknown>;
  refs: Record<string, RefValue>;
}

const ID_REGEX = /^[_a-zA-Z][\w_]*$/;
const PRINTABLE_ASCII_REGEX = /^[\x20-\x7E]+$/;

function extractReservedKeywords(textualModel: TextualModel | null | undefined): Set<string> {
  const kws = new Set<string>();
  for (const rl of textualModel?.rules ?? []) {
    for (const el of rl.elements ?? []) {
      if (el.kind === "keyword" && typeof el.value === "string" && ID_REGEX.test(el.value)) {
        kws.add(el.value);
      }
    }
  }
  return kws;
}

/**
 * Presence invariants (descriptor `PresenceConstraint {owner_class, attributes}`): an instance of the
 * owner class, or of a subclass, stores at least one of the listed attributes. Read from the abstract
 * model's invariants (kind `presence` or `PresenceConstraint`) and from `integration.constraints`.
 */
interface PresenceInvariant {
  ownerClass: string;
  attributes: string[];
}

function presenceInvariants(abstractModel: AbstractModel | null | undefined): PresenceInvariant[] {
  const out: PresenceInvariant[] = [];
  const add = (inv: InvariantDef) => {
    const ownerClass = inv.owner_class ?? inv.target_class;
    if (ownerClass && Array.isArray(inv.attributes)) out.push({ ownerClass, attributes: inv.attributes });
  };
  for (const inv of abstractModel?.invariants ?? []) {
    if (inv.kind === "presence" || inv.kind === "PresenceConstraint") add(inv);
  }
  for (const c of abstractModel?.integration?.constraints ?? []) {
    if (c.kind === "PresenceConstraint") add(c);
  }
  return out;
}

function isSubtypeName(
  classes: Map<string, ClassDef>,
  subName: string,
  expectedTarget: string
): boolean {
  return conformsTo(classes, subName, expectedTarget);
}

export function validateSemanticStore(
  abstractModel: AbstractModel | null | undefined,
  textualModel: TextualModel | null | undefined,
  objects: StoreObjectInput[]
): ValidationResult {
  const errors: string[] = [];
  const classes = new Map<string, ClassDef>();
  for (const c of abstractModel?.classes ?? []) {
    classes.set(c.name, c);
  }

  const keywords = extractReservedKeywords(textualModel);
  const invariants: InvariantDef[] = abstractModel?.invariants ?? [];
  const presence = presenceInvariants(abstractModel);
  const objById = new Map<string, StoreObjectInput>();

  for (const obj of objects) {
    if (objById.has(obj.id)) {
      errors.push(`Duplicate stable object identity '${obj.id}'`);
    } else {
      objById.set(obj.id, obj);
    }
  }
  for (const obj of objects) {
    if (obj.ownerId !== undefined && obj.ownerId !== null) {
      if (obj.ownerId === obj.id) {
        errors.push(`Object '${obj.id}' cannot own itself`);
      } else if (!objById.has(obj.ownerId)) {
        errors.push(`Object '${obj.id}' references nonexistent owner '${obj.ownerId}'`);
      } else {
        const visited = new Set<string>([obj.id]);
        let cur: string | undefined = obj.ownerId;
        while (cur !== undefined && cur !== null) {
          if (visited.has(cur)) {
            errors.push(`Containment cycle detected involving '${obj.id}'`);
            break;
          }
          visited.add(cur);
          cur = objById.get(cur)?.ownerId;
        }
      }
    }
  }

  const uniqueSeen = new Map<string, Map<string, string>>();
  const containmentCounts = new Map<string, number>();
  // Models are forests: an object without an owner is top-level (in the editor, an element of the session
  // object's containments when one can hold it), never an invalid containment.
  const rootCls = abstractModel?.session_class ?? "";

  for (const obj of objects) {
    const cdef = classes.get(obj.className);
    if (!cdef) {
      errors.push(`Unknown class '${obj.className}' on object '${obj.id}'`);
      continue;
    }

    const parentCls = obj.ownerId && objById.get(obj.ownerId) ? objById.get(obj.ownerId)!.className : rootCls;
    const parentKey = obj.ownerId ?? "__root__";
    const parentDef = classes.get(parentCls);
    if (parentDef) {
      const cref = (parentDef.references ?? []).find(
        (r) => r.containment && isSubtypeName(classes, obj.className, r.target)
      );
      if (cref) {
        const ck = `${parentKey}:${parentCls}.${cref.name}`;
        containmentCounts.set(ck, (containmentCounts.get(ck) ?? 0) + 1);
      } else if (obj.className !== rootCls && obj.ownerId) {
        errors.push(`Invalid containment owner '${parentCls}' for '${obj.className}' on '${obj.id}'`);
      }
    }

    for (const attr of cdef.attributes ?? []) {
      const val = obj.attrs[attr.name];
      const isReq = attr.required !== false && attr.default === undefined;
      if (val === undefined || val === null || (typeof val === "string" && val.length === 0)) {
        if (isReq) {
          errors.push(`Required attribute '${obj.className}.${attr.name}' is missing or empty on '${obj.id}'`);
        }
        continue;
      }

      if (attr.type === "String") {
        if (typeof val !== "string") {
          errors.push(`Attribute '${obj.className}.${attr.name}' must be String on '${obj.id}'`);
          continue;
        }
        const lexInvs = invariants.filter(
          (inv) => inv.kind === "lexical_domain" && inv.target_class === obj.className && inv.attribute === attr.name && inv.domain
        );
        const effectiveDom = lexInvs.some((inv) => inv.domain === "ID") ? "ID" : (attr.lexical_domain || "STRING");

        if (effectiveDom === "ID") {
          if (!ID_REGEX.test(val)) {
            errors.push(`Value '${val}' for '${obj.className}.${attr.name}' violates ID lexical domain`);
          } else if (keywords.has(val)) {
            errors.push(`Value '${val}' for '${obj.className}.${attr.name}' is a reserved keyword`);
          }
        } else if (effectiveDom === "STRING") {
          if (!PRINTABLE_ASCII_REGEX.test(val)) {
            errors.push(`Value '${val}' for '${obj.className}.${attr.name}' contains unsupported non-ASCII or control characters`);
          }
        }
      } else if (attr.type === "Int") {
        if (typeof val !== "number" || !Number.isInteger(val)) {
          errors.push(`Attribute '${obj.className}.${attr.name}' must be Int on '${obj.id}'`);
        }
      } else if (attr.type === "Boolean") {
        if (typeof val !== "boolean") {
          errors.push(`Attribute '${obj.className}.${attr.name}' must be Boolean on '${obj.id}'`);
        }
      }
    }

    for (const ref of cdef.references ?? []) {
      if (ref.containment) continue;
      const path = `${obj.className}.${ref.name}`;
      const targets = refTargets(obj.refs[ref.name]);
      const lower = Number(ref.lower ?? 0);
      if (targets.length === 0) {
        if (lower >= 1) {
          errors.push(`Required reference '${path}' is missing on '${obj.id}'`);
        }
        continue;
      }
      const many = isManyUpper(ref.upper);
      if (ref.upper !== "*" && Number(ref.upper) === 0) {
        errors.push(`Reference '${path}' is populated on '${obj.id}' despite upper bound 0`);
      } else if (!many && targets.length > 1) {
        errors.push(`Single-valued reference '${path}' has ${targets.length} targets on '${obj.id}'`);
      } else if (many && ref.upper !== "*" && Number(ref.upper) !== -1 && targets.length > Number(ref.upper)) {
        errors.push(`Reference upper-bound violation on '${path}' of '${obj.id}': count ${targets.length} > upper ${ref.upper}`);
      }
      if (targets.length < lower) {
        errors.push(`Reference lower-bound violation on '${path}' of '${obj.id}': count ${targets.length} < lower ${lower}`);
      }
      if (new Set(targets).size !== targets.length) {
        errors.push(`Duplicate target in reference '${path}' on '${obj.id}'`);
      }
      for (const targetId of targets) {
        const targetObj = objById.get(targetId);
        if (!targetObj) {
          errors.push(`Dangling reference '${path}' -> '${targetId}' on '${obj.id}'`);
        } else if (!isSubtypeName(classes, targetObj.className, ref.target)) {
          errors.push(`Reference '${path}' targets '${targetObj.className}', expected '${ref.target}'`);
        }
      }
    }

    for (const pinv of presence) {
      if (!isSubtypeName(classes, obj.className, pinv.ownerClass)) continue;
      const stored = pinv.attributes.some((a) => obj.attrs[a] !== undefined && obj.attrs[a] !== null);
      if (!stored) {
        errors.push(
          `Presence invariant violated on '${obj.id}': '${obj.className}' stores none of ${pinv.attributes
            .map((a) => `'${pinv.ownerClass}.${a}'`)
            .join(", ")}`
        );
      }
    }

    for (const inv of invariants) {
      if (inv.kind === "unique" && inv.target_class === obj.className && inv.attribute) {
        const val = obj.attrs[inv.attribute];
        if (val !== undefined && val !== null) {
          const invKey = `global:${inv.id}:${obj.className}.${inv.attribute}`;
          let seen = uniqueSeen.get(invKey);
          if (!seen) {
            seen = new Map();
            uniqueSeen.set(invKey, seen);
          }
          const sval = String(val);
          if (seen.has(sval)) {
            errors.push(`Uniqueness violation (${inv.id}): duplicate '${obj.className}.${inv.attribute}' value '${sval}'`);
          } else {
            seen.set(sval, obj.id);
          }
        }
      } else if (inv.kind === "unique_within" && inv.target_class === obj.className && inv.attribute) {
        const val = obj.attrs[inv.attribute];
        if (val !== undefined && val !== null) {
          const scopeKey = obj.ownerId ?? "__root__";
          const invKey = `local:${inv.id}:${scopeKey}:${obj.className}.${inv.attribute}`;
          let seen = uniqueSeen.get(invKey);
          if (!seen) {
            seen = new Map();
            uniqueSeen.set(invKey, seen);
          }
          const sval = String(val);
          if (seen.has(sval)) {
            errors.push(`Container-local uniqueness violation (${inv.id}): duplicate '${obj.className}.${inv.attribute}' value '${sval}' in '${scopeKey}'`);
          } else {
            seen.set(sval, obj.id);
          }
        }
      }
    }
  }

  for (const [ck, count] of containmentCounts.entries()) {
    const [, refPath] = ck.split(":", 2);
    const [pCls, rName] = refPath.split(".", 2);
    const pDef = classes.get(pCls);
    const cref = (pDef?.references ?? []).find((r) => r.name === rName);
    if (cref && cref.upper !== "*" && count > Number(cref.upper)) {
      errors.push(`Containment upper-bound violation on '${refPath}': count ${count} > upper ${cref.upper}`);
    }
  }

  const rootDef = classes.get(rootCls);
  if (rootDef) {
    for (const cref of rootDef.references ?? []) {
      if (!cref.containment) continue;
      const lower = Number(cref.lower ?? 0);
      if (lower > 0) {
        const count = containmentCounts.get(`__root__:${rootCls}.${cref.name}`) ?? 0;
        if (count < lower) {
          errors.push(`Missing mandatory containment '${rootCls}.${cref.name}': count ${count} < lower ${lower}`);
        }
      }
    }
  }
  for (const obj of objects) {
    const cdef = classes.get(obj.className);
    if (!cdef) continue;
    for (const cref of cdef.references ?? []) {
      if (!cref.containment) continue;
      const lower = Number(cref.lower ?? 0);
      if (lower > 0) {
        const count = containmentCounts.get(`${obj.id}:${obj.className}.${cref.name}`) ?? 0;
        if (count < lower) {
          errors.push(`Missing mandatory containment '${obj.className}.${cref.name}' on '${obj.id}': count ${count} < lower ${lower}`);
        }
      }
    }
  }

  return { valid: errors.length === 0, errors };
}

function getAllFeatures(clf: EcoreClassifierLike): EcoreFeatureLike[] {
  // ecore.js derives eAllStructuralFeatures as a plain array (own and inherited features); an EList
  // is accepted too. Only without either are the class's own features used.
  const all = clf.get("eAllStructuralFeatures") as unknown;
  if (Array.isArray(all)) return all as EcoreFeatureLike[];
  if (all && typeof (all as EcoreListLike<EcoreFeatureLike>).array === "function") {
    return (all as EcoreListLike<EcoreFeatureLike>).array();
  }
  return clf.get("eStructuralFeatures").array();
}

export function validateEcoreStore(
  store: EcoreSessionStore,
  textualModel: TextualModel | null | undefined,
  candidateObjects?: SemanticObjectDTO[],
  descriptor?: AbstractModel | null
): ValidationResult {
  const pkg = store.pkg;
  const rootClsName = store.root?.eClass?.get("name") ?? descriptor?.session_class ?? "";
  const descClassesByName = new Map<string, ClassDef>();
  for (const dc of descriptor?.classes ?? []) {
    descClassesByName.set(dc.name, dc);
  }

  const classes: ClassDef[] = [];
  for (const clf of pkg.get("eClassifiers").array()) {
    if (clf.eClass !== Ecore.EClass) continue;
    const cname = clf.get("name");
    const descCls = descClassesByName.get(cname);
    const descAttrs = new Map<string, AttrDef>();
    for (const da of descCls?.attributes ?? []) {
      descAttrs.set(da.name, da);
    }

    const supertypes: string[] = [];
    const supers = clf.get("eSuperTypes");
    if (supers && typeof supers.array === "function") {
      for (const s of supers.array()) supertypes.push(s.get("name"));
    }

    const attributes: AttrDef[] = [];
    const references: RefDef[] = [];
    for (const sf of getAllFeatures(clf)) {
      const fname = sf.get("name");
      if (sf.eClass === Ecore.EAttribute) {
        const et = sf.get("eType");
        const etName = et?.get?.("name") ?? "";
        const typeStr =
          et === Ecore.EInt || etName === "EInt"
            ? "Int"
            : et === Ecore.EBoolean || etName === "EBoolean"
              ? "Boolean"
              : "String";
        const lb = Number(sf.get("lowerBound") ?? 0);
        const da = descAttrs.get(fname);
        attributes.push({
          name: fname,
          type: typeStr,
          required: lb >= 1,
          lexical_domain: da?.lexical_domain,
          default: da?.default,
        });
      } else if (sf.eClass === Ecore.EReference) {
        const rawUb = sf.get("upperBound");
        const ub = rawUb === undefined || rawUb === null ? 1 : Number(rawUb);
        const lb = Number(sf.get("lowerBound") ?? 0);
        references.push({
          name: fname,
          target: String(sf.get("eType")?.get?.("name") ?? ""),
          containment: Boolean(sf.get("containment")),
          lower: lb,
          upper: ub === -1 ? "*" : ub,
        });
      }
    }
    classes.push({ name: cname, supertypes, attributes, references });
  }

  const invariants: InvariantDef[] = [...(descriptor?.invariants ?? [])];
  for (const c of descriptor?.integration?.constraints ?? []) {
    if (c.kind === "UniqueNameConstraint") {
      invariants.push({
        id: `uniq_${c.owner_class}_${c.attribute}`,
        kind: "unique",
        target_class: c.owner_class,
        attribute: c.attribute,
      });
    } else if (c.kind === "LexicalDomainConstraint") {
      invariants.push({
        id: `lex_${c.owner_class}_${c.attribute}`,
        kind: "lexical_domain",
        target_class: c.owner_class,
        attribute: c.attribute,
        domain: c.domain,
      });
    } else if (c.kind === "PresenceConstraint") {
      invariants.push({
        id: `pres_${c.owner_class}_${(c.attributes ?? []).join("_")}`,
        kind: "presence",
        owner_class: c.owner_class,
        attributes: c.attributes ?? [],
      });
    }
  }

  const ecoreAbstract: AbstractModel = {
    name: pkg.get("name"),
    session_class: rootClsName,
    classes,
    invariants,
  };

  const objs = candidateObjects ?? store.toDtos();
  const res = validateSemanticStore(ecoreAbstract, textualModel, objs);

  if (!candidateObjects) {
    for (const [id, eo] of store.eobjectsById.entries()) {
      if (id === "__root__") continue;
      if (!eo.eContainer || !eo.eContainingFeature) {
        res.errors.push(`Live EObject '${id}' (${eo.eClass?.get("name")}) has no eContainer/eContainingFeature`);
      }
    }
  }

  return { valid: res.errors.length === 0, errors: res.errors };
}
