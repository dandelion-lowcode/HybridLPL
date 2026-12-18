/**
 * Types of the product data embedded in the offline page. `build.ts` writes the actual module to
 * `.build/data.ts` for the chosen product and redirects this import to it at bundle time; this file only
 * lets the type checker see the offline sources without a build.
 */
export declare const productPath: string;
export declare const modules: Record<string, unknown>;
export declare const files: Record<string, string>;
