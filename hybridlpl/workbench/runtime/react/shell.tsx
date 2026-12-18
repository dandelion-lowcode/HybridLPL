/**
 * Resizable IDE body of the interactive workbench, built on Astryx's Resizable system: an optional
 * left panel, the center and an optional right panel. Each side panel is sized by `useResizable`
 * (pixel default / min / max, collapsible, keyboard steps, sizes and collapse state saved per view
 * in localStorage by its `autoSaveId`), with an Astryx `ResizeHandle` between it and the center. The
 * center keeps at least 320px: a side's live maximum shrinks when the window or the other side leaves
 * less room.
 *
 * The compact view (?compact=1) does not use it: it keeps the original fixed-width layout.
 */
import { type ReactNode, useEffect, useRef, useState } from "react";
import { ResizeHandle, useResizable } from "@astryxdesign/core/Resizable";

export interface ResizableShellProps {
  layoutId: string;
  left?: ReactNode;
  center: ReactNode;
  right?: ReactNode;
  /** Accessible names of the side panels' handles. */
  leftLabel?: string;
  rightLabel?: string;
}

const LEFT = { defaultSize: 232, minSize: 180, maxSize: 520 };
const RIGHT = { defaultSize: 288, minSize: 200, maxSize: 560 };
const CENTER_MIN = 320;
const HANDLE = 1;

export function ResizableShell({ layoutId, left, center, right, leftLabel, rightLabel }: ResizableShellProps) {
  const row = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(() => window.innerWidth);
  useEffect(() => {
    const el = row.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const hasLeft = left !== undefined;
  const hasRight = right !== undefined;
  // Live maxima from the room the center leaves (the last known sizes of the other side)
  const [sizes, setSizes] = useState({ left: 0, right: 0 });
  const room = (other: number) => Math.max(0, width - CENTER_MIN - other - 2 * HANDLE);
  const leftRegion = useResizable({
    defaultSize: LEFT.defaultSize,
    minSize: LEFT.minSize,
    maxSize: Math.max(LEFT.minSize, Math.min(LEFT.maxSize, room(hasRight ? sizes.right : 0))),
    collapsible: true,
    autoSaveId: `hlpl-ax-shell-${layoutId}-left`,
  });
  const rightRegion = useResizable({
    defaultSize: RIGHT.defaultSize,
    minSize: RIGHT.minSize,
    maxSize: Math.max(RIGHT.minSize, Math.min(RIGHT.maxSize, room(hasLeft ? sizes.left : 0))),
    collapsible: true,
    autoSaveId: `hlpl-ax-shell-${layoutId}-right`,
  });
  const leftWidth = hasLeft && !leftRegion.isCollapsed ? leftRegion.size : 0;
  const rightWidth = hasRight && !rightRegion.isCollapsed ? rightRegion.size : 0;
  useEffect(() => {
    if (sizes.left !== leftWidth || sizes.right !== rightWidth) setSizes({ left: leftWidth, right: rightWidth });
  }, [leftWidth, rightWidth, sizes]);

  return (
    <div className="ax-shell" ref={row}>
      {hasLeft && (
        <>
          <div className="ax-shell-side ax-shell-left" style={{ width: leftWidth }} hidden={leftWidth === 0 ? true : undefined}>
            {left}
          </div>
          <ResizeHandle resizable={leftRegion} label={leftLabel ?? "Resize left panel"} hasDivider />
        </>
      )}
      <div className="ax-shell-center" style={{ minWidth: CENTER_MIN }}>{center}</div>
      {hasRight && (
        <>
          <ResizeHandle resizable={rightRegion} label={rightLabel ?? "Resize right panel"} hasDivider isReversed />
          <div className="ax-shell-side ax-shell-right" style={{ width: rightWidth }} hidden={rightWidth === 0 ? true : undefined}>
            {right}
          </div>
        </>
      )}
    </div>
  );
}
