/**
 * Read-only Monaco editor for the family's UVL (with the derived compatibility constraints appended):
 * UVL syntax highlighting, indentation folding, find, and the violated derived constraints of the
 * current configuration marked in the text and the gutter.
 */
import * as monaco from "monaco-editor";

const LANG = "uvl";
const THEME = "hlpl-uvl";
let registered = false;

function register(): void {
  if (registered) return;
  registered = true;
  monaco.languages.register({ id: LANG, extensions: [".uvl"] });
  monaco.languages.setLanguageConfiguration(LANG, {
    comments: { lineComment: "//", blockComment: ["/*", "*/"] },
    brackets: [["{", "}"], ["[", "]"], ["(", ")"]],
    autoClosingPairs: [{ open: "{", close: "}" }, { open: "[", close: "]" }, { open: "(", close: ")" }, { open: '"', close: '"' }],
    folding: { offSide: true },
  });
  monaco.languages.setMonarchTokensProvider(LANG, {
    sections: ["namespace", "features", "constraints", "imports", "include"],
    groups: ["mandatory", "optional", "alternative", "or"],
    types: ["Integer", "String", "Boolean", "Real"],
    literals: ["true", "false"],
    tokenizer: {
      root: [
        [/\/\/.*$/, "comment"],
        [/\/\*/, "comment", "@comment"],
        [/"([^"\\]|\\.)*"/, "string"],
        [/<=>|=>|==|!=|<=|>=|&|\||!|<|>|\+|-|\*|\//, "operator"],
        [/\bcardinality\b/, "keyword.group"],
        [/\[\d+(\.\.(\d+|\*))?\]/, "number.cardinality"],
        [/\b\d+(\.\d+)?\b/, "number"],
        [
          /[A-Za-z_][\w.]*/,
          {
            cases: {
              "@sections": "keyword.section",
              "@groups": "keyword.group",
              "@types": "type",
              "@literals": "constant",
              "@default": "identifier",
            },
          },
        ],
        [/[{}()[\]]/, "delimiter.bracket"],
        [/,/, "delimiter"],
      ],
      comment: [
        [/\*\//, "comment", "@pop"],
        [/[^*]+/, "comment"],
        [/\*/, "comment"],
      ],
    },
  });
  monaco.editor.defineTheme(THEME, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "keyword.section", foreground: "2563eb", fontStyle: "bold" },
      { token: "keyword.group", foreground: "7c3aed", fontStyle: "bold" },
      { token: "type", foreground: "0f766e" },
      { token: "constant", foreground: "0f766e" },
      { token: "operator", foreground: "b45309", fontStyle: "bold" },
      { token: "number", foreground: "0369a1" },
      { token: "number.cardinality", foreground: "0369a1" },
      { token: "string", foreground: "15803d" },
      { token: "comment", foreground: "64748b", fontStyle: "italic" },
      { token: "identifier", foreground: "0f172a" },
    ],
    colors: {
      "editor.background": "#ffffff",
      "editorLineNumber.foreground": "#94a3b8",
      "editorLineNumber.activeForeground": "#334155",
      "editorIndentGuide.background1": "#e2e8f0",
      "editor.lineHighlightBackground": "#f8fafc",
    },
  });
}

let editor: monaco.editor.IStandaloneCodeEditor | null = null;

/**
 * Shows `text` in a read-only UVL editor inside `host`. `violated` lists the 1-based lines of the
 * derived constraints that the current configuration violates.
 */
export function mountUvlEditor(host: HTMLElement, text: string, violated: { line: number; message: string }[]): void {
  register();
  editor?.dispose();
  editor = monaco.editor.create(host, {
    value: text,
    language: LANG,
    theme: THEME,
    readOnly: true,
    domReadOnly: false,
    automaticLayout: true,
    minimap: { enabled: false },
    fontSize: 12,
    lineHeight: 20,
    fontFamily: getComputedStyle(document.documentElement).getPropertyValue("--mono").trim() || undefined,
    padding: { top: 10, bottom: 10 },
    scrollBeyondLastLine: false,
    renderLineHighlight: "gutter",
    overviewRulerLanes: 0,
    folding: true,
    foldingStrategy: "indentation",
    showFoldingControls: "mouseover",
    glyphMargin: violated.length > 0,
    wordWrap: "off",
    guides: { indentation: true },
    fixedOverflowWidgets: true,
  });
  const model = editor.getModel()!;
  editor.createDecorationsCollection(
    violated.map((v) => ({
      range: new monaco.Range(v.line, 1, v.line, model.getLineMaxColumn(v.line)),
      options: {
        isWholeLine: true,
        className: "uvl-violated-line",
        glyphMarginClassName: "uvl-violated-glyph",
        glyphMarginHoverMessage: { value: v.message },
        hoverMessage: { value: v.message },
      },
    })),
  );
}

/** Disposes the UVL editor (when its tab is left). */
export function disposeUvlEditor(): void {
  editor?.dispose();
  editor = null;
}
