/**
 * Drop-in replacement for AI Video Studio:
 *   src/app/api/jobs/route.ts
 *
 * Bridges the existing Next.js frontend to the Fookin Clipped production backend.
 * Falls back to local JSON file if FOOKIN_CLIPPED_URL is not set.
 */

import { randomUUID } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";

const FOOKIN_CLIPPED_URL = process.env.FOOKIN_CLIPPED_URL || "http://127.0.0.1:8741";
const USE_FOOKIN_CLIPPED = process.env.USE_FOOKIN_CLIPPED !== "false";

type VideoProject = {
  id: string;
  name: string;
  prompt: string;
  format: string;
  voiceover: boolean;
  status: string;
  createdAt: string;
};

type ProductionJob = {
  id: string;
  projectId: string;
  projectName: string;
  status: "queued" | "processing" | "completed" | "failed";
  createdAt: string;
  message: string;
  progress?: number;
  videoUrl?: string;
  fookin-clippedJobId?: string;
};

const dataDirectory = path.join(process.cwd(), "data");
const projectsFile = path.join(dataDirectory, "projects.json");
const jobsFile = path.join(dataDirectory, "jobs.json");

async function readJsonFile<T>(file: string, fallback: T): Promise<T> {
  try {
    return JSON.parse(await readFile(file, "utf8")) as T;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return fallback;
    throw error;
  }
}

async function writeJsonFile(file: string, value: unknown) {
  await mkdir(dataDirectory, { recursive: true });
  await writeFile(file, JSON.stringify(value, null, 2), "utf8");
}

function mapFookin ClippedStatus(status: string): ProductionJob["status"] {
  switch (status) {
    case "pending":
    case "queued":
      return "queued";
    case "planning":
    case "voiceover":
    case "rendering":
    case "ai_video":
    case "retrying":
      return "processing";
    case "completed":
      return "completed";
    case "failed":
    case "cancelled":
      return "failed";
    default:
      return "queued";
  }
}

function mapFookin ClippedJob(aether: any, projectId: string, projectName: string): ProductionJob {
  const status = mapFookin ClippedStatus(jobData.status);
  let message = "Waiting for production worker...";
  if (status === "processing") {
    const stage = jobData.status;
    message = `Processing (${stage}) – ${Math.round((jobData.progress || 0) * 100)}%`;
  } else if (status === "completed") {
    message = "Video rendered successfully.";
  } else if (status === "failed") {
    message = jobData.error_message || "Production failed.";
  }

  return {
    id: jobData.id,
    projectId,
    projectName,
    status,
    createdAt: jobData.created_at || new Date().toISOString(),
    message,
    progress: jobData.progress,
    videoUrl: jobData.video_path ? `${FOOKIN_CLIPPED_URL}/jobs/${jobData.id}/video` : undefined,
    fookin-clippedJobId: jobData.id,
  };
}

// ── GET /api/jobs ────────────────────────────────────────────────
export async function GET() {
  try {
    if (USE_FOOKIN_CLIPPED) {
      try {
        const res = await fetch(`${FOOKIN_CLIPPED_URL}/jobs?limit=100`, { cache: "no-store" });
        if (res.ok) {
          const data = await res.json();
          const jobs: ProductionJob[] = (data || []).map((j: any) =>
            mapFookin ClippedJob(j, j.metadata?.projectId || j.id, j.title)
          );
          return NextResponse.json({ jobs, source: "fookin-clipped" });
        }
      } catch {
        // fall through to local
      }
    }

    const jobs = await readJsonFile<ProductionJob[]>(jobsFile, []);
    return NextResponse.json({ jobs, source: "local" });
  } catch {
    return NextResponse.json({ error: "Unable to read production jobs." }, { status: 500 });
  }
}

// ── POST /api/jobs ───────────────────────────────────────────────
export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { projectId?: unknown };
    if (typeof body.projectId !== "string" || !body.projectId.trim()) {
      return NextResponse.json({ error: "A project ID is required." }, { status: 400 });
    }

    const projects = await readJsonFile<VideoProject[]>(projectsFile, []);
    const project = projects.find((item) => item.id === body.projectId);
    if (!project) {
      return NextResponse.json(
        { error: "Project not found. Refresh the dashboard and try again." },
        { status: 404 }
      );
    }

    // ── Prefer Fookin Clipped backend ───────────────────────────────
    if (USE_FOOKIN_CLIPPED) {
      try {
        const payload = {
          title: project.name,
          prompt: project.prompt,
          priority: 10,
          resolution: project.format.includes("9:16") ? "1080x1920" : "1920x1080",
          fps: 30,
          enable_ai_video: false,
          style: "cinematic, clean, professional",
          max_scenes: 6,
        };

        const res = await fetch(`${FOOKIN_CLIPPED_URL}/jobs`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

        if (res.ok) {
          const fookin-clippedJob = await res.json();
          const job = mapFookin ClippedJob(fookin-clippedJob, project.id, project.name);

          // Keep a local mirror for the dashboard
          const localJobs = await readJsonFile<ProductionJob[]>(jobsFile, []);
          localJobs.unshift(job);
          project.status = "Queued for production";
          await writeJsonFile(jobsFile, localJobs);
          await writeJsonFile(projectsFile, projects);

          return NextResponse.json({ job, source: "fookin-clipped" }, { status: 201 });
        }
      } catch (err) {
        console.error("Fookin Clipped unreachable, falling back to local queue", err);
      }
    }

    // ── Local JSON fallback (original behaviour) ─────────────────
    const jobs = await readJsonFile<ProductionJob[]>(jobsFile, []);
    const existing = jobs.find(
      (job) =>
        job.projectId === project.id &&
        (job.status === "queued" || job.status === "processing")
    );
    if (existing) {
      return NextResponse.json({
        job: existing,
        message: "This project is already in the production queue.",
      });
    }

    const job: ProductionJob = {
      id: randomUUID(),
      projectId: project.id,
      projectName: project.name,
      status: "queued",
      createdAt: new Date().toISOString(),
      message:
        "Waiting for a video-generation worker. Start Fookin Clipped (python main.py) to process jobs.",
    };

    jobs.unshift(job);
    project.status = "Queued for production";
    await writeJsonFile(jobsFile, jobs);
    await writeJsonFile(projectsFile, projects);
    return NextResponse.json({ job, source: "local" }, { status: 201 });
  } catch {
    return NextResponse.json(
      { error: "Unable to queue this project. Check the server terminal." },
      { status: 500 }
    );
  }
}
