/**
 * AI Video Studio – Unified Project Store
 * Atomic JSON persistence for projects (single-user prototype).
 * Compatible with both earlier persistence milestones and the production queue.
 */

import { mkdir, readFile, writeFile, rename } from "node:fs/promises";
import path from "node:path";
import { randomUUID } from "node:crypto";

export type ProjectStatus =
  | "Draft saved"
  | "Queued for production"
  | "Planning"
  | "Processing"
  | "Completed"
  | "Failed";

export type VideoProject = {
  id: string;
  name: string;
  prompt: string;
  format: string;
  voiceover: boolean;
  style: string;
  status: ProjectStatus | string;
  createdAt: string;
  updatedAt?: string;
};

const dataDirectory = path.join(process.cwd(), "data");
const dataFile = path.join(dataDirectory, "projects.json");

const ALLOWED_FORMATS = [
  "16:9 YouTube",
  "9:16 TikTok / Reels / Shorts",
  "1:1 Square social video",
];

async function ensureDataFile() {
  await mkdir(dataDirectory, { recursive: true });
  try {
    await readFile(dataFile, "utf8");
  } catch {
    await writeFile(dataFile, "[]\n", "utf8");
  }
}

async function atomicWrite(file: string, data: unknown) {
  await mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${randomUUID()}.tmp`;
  await writeFile(tmp, `${JSON.stringify(data, null, 2)}\n`, "utf8");
  await rename(tmp, file);
}

export async function listProjects(): Promise<VideoProject[]> {
  await ensureDataFile();
  try {
    const raw = await readFile(dataFile, "utf8");
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed as VideoProject[];
  } catch {
    return [];
  }
}

export async function getProject(id: string): Promise<VideoProject | null> {
  const projects = await listProjects();
  return projects.find((p) => p.id === id) ?? null;
}

export async function createProject(input: {
  name?: string;
  title?: string; // legacy field from older milestone
  prompt: string;
  format?: string;
  voiceover?: boolean;
  style?: string;
}): Promise<VideoProject> {
  const projects = await listProjects();

  const name =
    (typeof input.name === "string" && input.name.trim()) ||
    (typeof input.title === "string" && input.title.trim()) ||
    "Untitled video";

  const format =
    typeof input.format === "string" && ALLOWED_FORMATS.includes(input.format)
      ? input.format
      : "16:9 YouTube";

  const project: VideoProject = {
    id: randomUUID(),
    name: name.slice(0, 120),
    prompt: input.prompt.trim().slice(0, 10000),
    format,
    voiceover: input.voiceover === true,
    style: (input.style || "Cinematic").slice(0, 80),
    status: "Draft saved",
    createdAt: new Date().toISOString(),
  };

  projects.unshift(project);
  await atomicWrite(dataFile, projects);
  return project;
}

export async function updateProject(
  id: string,
  updates: Partial<Pick<VideoProject, "status" | "name" | "prompt" | "format" | "voiceover" | "style">>
): Promise<VideoProject | null> {
  const projects = await listProjects();
  const idx = projects.findIndex((p) => p.id === id);
  if (idx === -1) return null;

  projects[idx] = {
    ...projects[idx],
    ...updates,
    updatedAt: new Date().toISOString(),
  };
  await atomicWrite(dataFile, projects);
  return projects[idx];
}

export async function deleteProject(id: string): Promise<boolean> {
  const projects = await listProjects();
  const next = projects.filter((p) => p.id !== id);
  if (next.length === projects.length) return false;
  await atomicWrite(dataFile, next);
  return true;
}
