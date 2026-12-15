/**
 * AI Video Studio – Projects API
 * Unified with both persistence milestones + production-ready fields.
 */

import { NextResponse } from "next/server";
import {
  listProjects,
  createProject,
  getProject,
  updateProject,
  deleteProject,
} from "@/lib/project-store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    return NextResponse.json({ projects: await listProjects() });
  } catch {
    return NextResponse.json(
      { error: "Unable to read saved projects." },
      { status: 500 }
    );
  }
}

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as Record<string, unknown>;

    const prompt =
      typeof body.prompt === "string" ? body.prompt.trim() : "";
    if (!prompt) {
      return NextResponse.json(
        { error: "A video description is required." },
        { status: 400 }
      );
    }

    const project = await createProject({
      name: typeof body.name === "string" ? body.name : undefined,
      title: typeof body.title === "string" ? body.title : undefined,
      prompt,
      format: typeof body.format === "string" ? body.format : undefined,
      voiceover: body.voiceover === true,
      style: typeof body.style === "string" ? body.style : undefined,
    });

    return NextResponse.json({ project }, { status: 201 });
  } catch {
    return NextResponse.json(
      { error: "Unable to save the project. Check the server terminal." },
      { status: 500 }
    );
  }
}

export async function PATCH(request: Request) {
  try {
    const body = (await request.json()) as Record<string, unknown>;
    const id = typeof body.id === "string" ? body.id : "";
    if (!id) {
      return NextResponse.json({ error: "Project ID is required." }, { status: 400 });
    }

    const updates: Record<string, unknown> = {};
    if (typeof body.status === "string") updates.status = body.status;
    if (typeof body.name === "string") updates.name = body.name;
    if (typeof body.prompt === "string") updates.prompt = body.prompt;
    if (typeof body.format === "string") updates.format = body.format;
    if (typeof body.voiceover === "boolean") updates.voiceover = body.voiceover;
    if (typeof body.style === "string") updates.style = body.style;

    const project = await updateProject(id, updates as any);
    if (!project) {
      return NextResponse.json({ error: "Project not found." }, { status: 404 });
    }
    return NextResponse.json({ project });
  } catch {
    return NextResponse.json({ error: "Unable to update project." }, { status: 500 });
  }
}

export async function DELETE(request: Request) {
  try {
    const { searchParams } = new URL(request.url);
    const id = searchParams.get("id");
    if (!id) {
      return NextResponse.json({ error: "Project ID is required." }, { status: 400 });
    }
    const ok = await deleteProject(id);
    if (!ok) {
      return NextResponse.json({ error: "Project not found." }, { status: 404 });
    }
    return NextResponse.json({ deleted: true, id });
  } catch {
    return NextResponse.json({ error: "Unable to delete project." }, { status: 500 });
  }
}
