/**
 * Names that Langium reserves for the JavaScript runtime (langium 3.5.0, grammar/validation/validator.js).
 * The grammar generator (generators/ecore_product_generator.py, LANGIUM_RESERVED) gives a class or rule with
 * such a name the suffix "_"; these helpers map between class names and Langium type names.
 * tests/test_langium_names.py checks that both lists equal Langium's own.
 */
export const LANGIUM_RESERVED: ReadonlySet<string> = new Set(
  (
    "Array Int8Array Uint8Array Uint8ClampedArray Int16Array Uint16Array Int32Array Uint32Array Float32Array " +
    "Float64Array BigInt64Array BigUint64Array Map Set WeakMap WeakSet Error AggregateError EvalError InternalError " +
    "RangeError ReferenceError SyntaxError TypeError URIError BigInt RegExp Number Object Function Symbol String Math " +
    "NaN Infinity isFinite isNaN Buffer ArrayBuffer SharedArrayBuffer Atomics DataView JSON globalThis " +
    "decodeURIComponent decodeURI encodeURIComponent encodeURI parseInt parseFloat Promise Generator " +
    "GeneratorFunction AsyncFunction AsyncGenerator AsyncGeneratorFunction Reflect Proxy Date Intl eval undefined " +
    "langium"
  ).split(" ")
);
export const LANGIUM_RESERVED_SUFFIX = "_";

/** Langium type name of a class. */
export function classToLangiumType(className: string): string {
  return LANGIUM_RESERVED.has(className) ? className + LANGIUM_RESERVED_SUFFIX : className;
}

/** Class name of a Langium type name (inverse of classToLangiumType). */
export function langiumTypeToClass(typeName: string | undefined): string | undefined {
  if (typeName === undefined || !typeName.endsWith(LANGIUM_RESERVED_SUFFIX)) return typeName;
  const base = typeName.slice(0, -LANGIUM_RESERVED_SUFFIX.length);
  return LANGIUM_RESERVED.has(base) ? base : typeName;
}
