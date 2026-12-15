import { useEffect, useRef, useState } from "react";
import { MX_BRAND } from "./brand";

type Props = {
  /** Floor so the splash doesn’t flash off in 100ms on a warm cache */
  minMs?: number;
  /** Optional extra work (e.g. preload editor chunk) */
  extraTasks?: { label: string; weight?: number; run: () => Promise<void> }[];
  onDone?: () => void;
};

type Task = { label: string; weight: number; run: () => Promise<void> };

function loadImage(src: string): Promise<void> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve();
    img.onerror = () => resolve(); // don’t block boot forever on a missing asset
    img.src = src;
  });
}

function fontsReady(): Promise<void> {
  if (typeof document !== "undefined" && document.fonts?.ready) {
    return document.fonts.ready.then(() => undefined).catch(() => undefined);
  }
  return Promise.resolve();
}

/**
 * Boot progress reflects real tasks: brand images, fonts, optional extras.
 * Bar moves when work finishes — not on a fake timer.
 */
export function MarketXynBootSplash({
  minMs = 900,
  extraTasks = [],
  onDone,
}: Props) {
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState("Starting…");
  const [hide, setHide] = useState(false);
  const [fade, setFade] = useState(false);
  const doneRef = useRef(false);
  const extrasRef = useRef(extraTasks);
  extrasRef.current = extraTasks;
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  useEffect(() => {
    let cancelled = false;
    const started = performance.now();
    const extras = extrasRef.current || [];

    const tasks: Task[] = [
      {
        label: "Loading studio mark…",
        weight: 2,
        run: () => loadImage(MX_BRAND.logoSrc),
      },
      {
        label: "Loading splash art…",
        weight: 3,
        run: () => loadImage(MX_BRAND.splashSrc),
      },
      {
        label: "Preparing type…",
        weight: 1,
        run: () => fontsReady(),
      },
      ...extras.map((t) => ({
        label: t.label,
        weight: t.weight ?? 2,
        run: t.run,
      })),
    ];

    const totalWeight = tasks.reduce((s, t) => s + t.weight, 0) || 1;
    let completedWeight = 0;

    const bump = (label: string, weight: number) => {
      if (cancelled) return;
      completedWeight += weight;
      const pct = Math.min(100, Math.round((completedWeight / totalWeight) * 100));
      setStatus(label);
      setProgress(pct);
    };

    (async () => {
      for (const task of tasks) {
        if (cancelled) return;
        setStatus(task.label);
        try {
          await task.run();
        } catch {
          /* continue */
        }
        bump(task.label.replace("…", "") + " ✓", task.weight);
      }

      if (cancelled || doneRef.current) return;

      setStatus("Ready");
      setProgress(100);

      const elapsed = performance.now() - started;
      const waitMore = Math.max(0, minMs - elapsed);
      await new Promise((r) => setTimeout(r, waitMore));

      if (cancelled || doneRef.current) return;
      doneRef.current = true;
      setFade(true);
      window.setTimeout(() => {
        if (!cancelled) {
          setHide(true);
          onDoneRef.current?.();
        }
      }, 400);
    })();

    return () => {
      cancelled = true;
    };
  }, [minMs]);

  if (hide) return null;

  return (
    <div
      className={`mx-boot${fade ? " mx-boot--out" : ""}`}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={progress}
      aria-label={`Loading ${MX_BRAND.name}`}
    >
      <div className="mx-boot-stage">
        <img
          className="mx-boot-splash"
          src={MX_BRAND.splashSrc}
          alt=""
          onError={(e) => {
            (e.target as HTMLImageElement).src = MX_BRAND.logoSrc;
          }}
        />

        <div className="mx-boot-overlay">
          <p className="mx-boot-label">{status}</p>
          <div className="mx-boot-track" aria-hidden>
            <div className="mx-boot-fill" style={{ width: `${progress}%` }} />
          </div>
          <p className="mx-boot-pct">{progress}%</p>
        </div>
      </div>
    </div>
  );
}
