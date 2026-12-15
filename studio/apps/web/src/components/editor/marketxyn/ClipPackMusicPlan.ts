/** Music / character edit plan helpers for Clip Pack (Option A). */
export type PlanBeat = {
  label: string;
  description: string;
};

export type PlanClip = {
  id: string;
  title: string;
  reason: string;
  suggestedInOut?: string;
  musicSync?: string;
  priority: "must" | "strong" | "optional";
};

export type EditPlan = {
  analysis: {
    durationHint?: string;
    energy?: string;
    bpmHint?: string;
    approach?: string;
  };
  direction: string;
  progression: PlanBeat[];
  clips: PlanClip[];
  notes: string;
  backend?: string;
};

export function parseEditPlan(reply: string): EditPlan | null {
  try {
    const start = reply.indexOf("{");
    const end = reply.lastIndexOf("}");
    if (start < 0 || end <= start) return null;
    const j = JSON.parse(reply.slice(start, end + 1)) as {
      analysis?: {
        durationHint?: string;
        energy?: string;
        bpmHint?: string;
        approach?: string;
      };
      direction?: string;
      progression?: { label?: string; description?: string }[];
      clips?: {
        title?: string;
        reason?: string;
        suggestedInOut?: string;
        musicSync?: string;
        priority?: string;
      }[];
      notes?: string;
    };
    if (!j.direction && !j.progression && !j.clips) return null;
    const progression: PlanBeat[] = Array.isArray(j.progression)
      ? j.progression.map((b, i) => ({
          label: String(b.label || `Beat ${i + 1}`),
          description: String(b.description || ""),
        }))
      : [];
    const clips: PlanClip[] = Array.isArray(j.clips)
      ? j.clips.map((c, i) => ({
          id: `plan-clip-${i}`,
          title: String(c.title || `Clip ${i + 1}`),
          reason: String(c.reason || ""),
          suggestedInOut: c.suggestedInOut ? String(c.suggestedInOut) : undefined,
          musicSync: c.musicSync ? String(c.musicSync) : undefined,
          priority:
            c.priority === "must" || c.priority === "strong" || c.priority === "optional"
              ? c.priority
              : "strong",
        }))
      : [];
    return {
      analysis: {
        durationHint: j.analysis?.durationHint
          ? String(j.analysis.durationHint)
          : undefined,
        energy: j.analysis?.energy ? String(j.analysis.energy) : undefined,
        bpmHint: j.analysis?.bpmHint ? String(j.analysis.bpmHint) : undefined,
        approach: j.analysis?.approach
          ? String(j.analysis.approach)
          : undefined,
      },
      direction: String(j.direction || ""),
      progression,
      clips,
      notes: String(j.notes || ""),
      backend: "openrouter",
    };
  } catch {
    return null;
  }
}

export function localMusicPlan(
  lookingFor: string[],
  notAccepted: string[],
  topic: string,
  targetSeconds: number,
  uploadName: string | null,
): EditPlan {
  const want = lookingFor.length
    ? lookingFor.slice(0, 4).join("; ")
    : "cinematic character moments, impact frames, seamless cuts";
  const avoid = notAccepted.length
    ? notAccepted.slice(0, 3).join("; ")
    : "random funny cuts, weak openers, dialogue-heavy sections";
  const seed = topic || uploadName || "the source material";
  return {
    analysis: {
      durationHint: `${targetSeconds}s target`,
      energy: "match track energy — music stays in control",
      bpmHint: "estimate from track when uploaded",
      approach:
        "Rhythmic cuts; no forced dialogue; music dictates timing. Professional, seamless, not AI-slop.",
    },
    direction: `Music-driven character edit around ${seed}. Prioritize strong close-ups, transformation / power moments, and a clean final shot. Feel: ${want}. Avoid: ${avoid}.`,
    progression: [
      { label: "1. Opening", description: "Mystery / setup — weaker or quieter presence, establish mood." },
      { label: "2. Build-up", description: "Power emerging, close-ups, tension rising with the track." },
      { label: "3. First major impact", description: "First hard hit synced to a beat drop or accent." },
      { label: "4. Peak", description: "Largest visual moments — scale, fight, or transformation peak." },
      { label: "5. Ending", description: "Single strong final frame — character alone / resolved / intimidating." },
    ],
    clips: [
      { id: "plan-clip-0", title: "Opening presence / weaker state", reason: "Sets contrast for the later power moment.", suggestedInOut: "2–5s clean entry", musicSync: "Intro / low energy", priority: "must" },
      { id: "plan-clip-1", title: "Close-up / eyes / hands / weapon", reason: "Character focus the track can ride under.", suggestedInOut: "1–3s", musicSync: "Build", priority: "must" },
      { id: "plan-clip-2", title: "First impact / strike / reveal", reason: "Hard cut on beat.", suggestedInOut: "on accent", musicSync: "First drop or strong hit", priority: "must" },
      { id: "plan-clip-3", title: "Peak scale moment", reason: "Biggest visual for the loudest section of the track.", suggestedInOut: "3–8s continuous if possible", musicSync: "Peak / chorus", priority: "strong" },
      { id: "plan-clip-4", title: "Final standalone shot", reason: "Clean exit; no leftover chaos.", suggestedInOut: "hold 1–2s past last beat", musicSync: "Outro / last hit", priority: "must" },
    ],
    notes:
      "Local fallback plan. Start Operator + OPENROUTER_API_KEY for a track-aware plan. Pull real clips that match each row, then place on Timeline in this order.",
    backend: "local",
  };
}

export function detectMusicMode(
  lookingFor: string,
  notAccepted: string,
  notes: string,
  uploadName: string | null,
): boolean {
  const blob = `${lookingFor} ${notAccepted} ${notes} ${uploadName || ""}`.toLowerCase();
  const keys = [
    "music", "amv", "anime", "character edit", "soundtrack", "beat", "bpm",
    "track", "song", "cinematic", "transformation", "fookin",
  ];
  return keys.some((k) => blob.includes(k)) || Boolean(uploadName?.match(/\.(mp3|wav|m4a|aac|flac)$/i));
}
