/**
 * Astryx overlays shared by the interactive views (rendered once per page by `<Overlays />`):
 *
 * - an anchored Astryx Tooltip for targets that cannot wrap a Tooltip themselves (SVG edges of the
 *   feature diagram, rows of the TreeList on keyboard focus): `showTip(text, element)` / `hideTip()`;
 * - an Astryx Dialog that asks for a line of text, replacing `window.prompt`: `askText(question)`;
 * - an Astryx TextInput placed over a diagram node for its inline rename: `editInline(...)`.
 *   A page whose `window.prompt` was replaced by a script (the browser end-to-end tests stub it to
 *   answer and record the questions) keeps using that function, so the tests' contract stays.
 */
import { type FormEvent, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Tooltip } from "@astryxdesign/core/Tooltip";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Button } from "@astryxdesign/core/Button";

/* ───────── store ───────── */

interface TipState {
  text: string;
  rect: { left: number; top: number; width: number; height: number };
  placement: "above" | "below" | "start" | "end";
}
interface AskState {
  question: string;
  resolve: (v: string | null) => void;
}
interface InlineState {
  rect: { left: number; top: number; width: number };
  value: string;
  label: string;
  onCommit: (value: string) => void;
}
let tip: TipState | null = null;
let ask: AskState | null = null;
let inline: InlineState | null = null;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};

/** Shows an Astryx tooltip with `text` anchored to `target` (an element, or a point). */
export function showTip(
  text: string,
  target: Element | { x: number; y: number },
  placement: TipState["placement"] = "above",
): void {
  const r =
    target instanceof Element
      ? target.getBoundingClientRect()
      : { left: target.x - 1, top: target.y - 1, width: 2, height: 2 };
  tip = { text, rect: { left: r.left, top: r.top, width: r.width, height: r.height }, placement };
  emit();
}
export function hideTip(): void {
  if (!tip) return;
  tip = null;
  emit();
}

/** Asks for a line of text in an Astryx dialog; null if cancelled (like `window.prompt`). */
export function askText(question: string): Promise<string | null> {
  if (!String(window.prompt).includes("[native code]")) return Promise.resolve(window.prompt(question));
  ask?.resolve(null);
  return new Promise((resolve) => {
    ask = { question, resolve };
    emit();
  });
}

/**
 * Edits a value in place (the inline rename of a diagram node): an Astryx TextInput over `rect`
 * (viewport coordinates). Enter or leaving the field commits, Escape cancels; `onCommit` receives
 * the value only when it was committed.
 */
export function editInline(state: InlineState): void {
  inline = state;
  emit();
}

/* ───────── components ───────── */

function InlineEditor() {
  const state = useSyncExternalStore(subscribe, () => inline);
  const [value, setValue] = useState("");
  const done = useRef(false);
  useEffect(() => {
    if (!state) return;
    setValue(state.value);
    done.current = false;
    requestAnimationFrame(() => {
      const el = document.getElementById("ax-inline-edit") as HTMLInputElement | null;
      el?.focus();
      el?.select();
    });
  }, [state]);
  if (!state) return null;
  const finish = (commit: boolean, v: string) => {
    if (done.current) return;
    done.current = true;
    inline = null;
    emit();
    if (commit) state.onCommit(v);
  };
  return (
    <div className="ax-inline-edit" style={{ position: "fixed", left: state.rect.left, top: state.rect.top, width: state.rect.width, zIndex: 60 }}>
      <TextInput
        id="ax-inline-edit"
        label={state.label}
        isLabelHidden
        size="sm"
        value={value}
        onChange={setValue}
        onEnter={() => finish(true, (document.getElementById("ax-inline-edit") as HTMLInputElement | null)?.value ?? value)}
        {...({
          onKeyDown: (e: KeyboardEvent) => {
            if (e.key === "Escape") {
              e.preventDefault();
              finish(false, value);
            }
          },
          onBlur: (e: FocusEvent) => finish(true, (e.target as HTMLInputElement).value),
        } as Record<string, unknown>)}
      />
    </div>
  );
}

function AnchoredTip() {
  const state = useSyncExternalStore(subscribe, () => tip);
  const anchor = useRef<HTMLDivElement>(null);
  if (!state) return null;
  return (
    <>
      <div
        ref={anchor}
        aria-hidden="true"
        style={{
          position: "fixed",
          left: state.rect.left,
          top: state.rect.top,
          width: state.rect.width,
          height: state.rect.height,
          pointerEvents: "none",
        }}
      />
      <Tooltip key={`${state.text}@${state.rect.left},${state.rect.top}`} anchorRef={anchor} content={state.text} isOpen placement={state.placement} maxWidth={360} />
    </>
  );
}

function PromptDialog() {
  const state = useSyncExternalStore(subscribe, () => ask);
  const [value, setValue] = useState("");
  useEffect(() => setValue(""), [state]);
  const close = (v: string | null) => {
    if (!state) return;
    ask = null;
    emit();
    state.resolve(v);
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    close(value);
  };
  return (
    <Dialog isOpen={state !== null} onOpenChange={(open) => !open && close(null)} purpose="form" width={380}>
      <DialogHeader title={state?.question ?? ""} onOpenChange={(open) => !open && close(null)} />
      <form className="ax-prompt" onSubmit={submit}>
        <TextInput id="ax-prompt-input" label={state?.question ?? "Value"} isLabelHidden value={value} onChange={setValue} hasAutoFocus />
        <div className="ax-prompt-actions">
          <Button label="Cancel" variant="secondary" onClick={() => close(null)} />
          <Button label="OK" variant="primary" type="submit" />
        </div>
      </form>
    </Dialog>
  );
}

/** The page's shared overlays; render once inside the page's Theme. */
export function Overlays() {
  // A scroll or resize moves the anchor: hide the anchored tooltip
  useEffect(() => {
    const h = () => hideTip();
    window.addEventListener("resize", h);
    window.addEventListener("wheel", h, { passive: true });
    return () => {
      window.removeEventListener("resize", h);
      window.removeEventListener("wheel", h);
    };
  }, []);
  return (
    <>
      <AnchoredTip />
      <PromptDialog />
      <InlineEditor />
    </>
  );
}
