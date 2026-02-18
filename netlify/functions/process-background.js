import { getStore } from "@netlify/blobs";
import OpenAI from "openai";
import fs from "node:fs";

import {
  err,
  extractAudioToMp3,
  json,
  nowIso,
  requireAccess,
  safeBaseName,
  shortErr,
  summarizeToKb,
  tmpPath,
  transcribeWithWhisper,
} from "./lib.js";


async function setStatus(store, jobId, patch) {
  const raw = await store.get(`job:${jobId}:status`, { type: "text" });
  const cur = raw ? JSON.parse(raw) : { jobId };
  await store.set(`job:${jobId}:status`, JSON.stringify({ ...cur, ...patch }));
}


export default async (req) => {
  if (req.method !== "POST") return err("Method not allowed", { status: 405 });

  const deny = requireAccess(req);
  if (deny) return deny;

  const store = getStore("v2t");

  let jobId = "";
  try {
    const body = await req.json();
    jobId = String(body?.jobId || "").trim();
    if (!jobId) return err("Missing jobId", { status: 400 });

    const metaRaw = await store.get(`job:${jobId}:meta`, { type: "text" });
    if (!metaRaw) return err("Job not found", { status: 404 });
    const meta = JSON.parse(metaRaw);

    await setStatus(store, jobId, {
      status: "running",
      step: "extract_audio",
      progress: 0.08,
      startedAt: nowIso(),
    });

    const inputAb = await store.get(`job:${jobId}:input`, { type: "arrayBuffer" });
    if (!inputAb) throw new Error("Missing input bytes");
    const inputBytes = Buffer.from(new Uint8Array(inputAb));

    const inputName = safeBaseName(meta.filename || "upload");
    const inputPath = tmpPath(`v2t_${jobId}_${inputName}`);
    fs.writeFileSync(inputPath, inputBytes);

    const audioPath = tmpPath(`v2t_${jobId}_audio.mp3`);
    await extractAudioToMp3(inputPath, audioPath);

    await setStatus(store, jobId, { step: "transcribe", progress: 0.45 });

    if (!process.env.OPENAI_API_KEY) {
      throw new Error("OPENAI_API_KEY is not set");
    }
    const openai = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });
    const transcript = await transcribeWithWhisper(openai, audioPath, { language: meta.language });

    await setStatus(store, jobId, { step: "summarize", progress: 0.78 });

    const title = String(inputName).replace(/\.[a-z0-9]+$/i, "") || "Meeting";
    const kb = await summarizeToKb(openai, transcript, {
      title,
      sourceFilename: inputName,
      languageHint: meta.language,
    });

    await store.set(
      `job:${jobId}:result`,
      JSON.stringify({
        jobId,
        transcript,
        knowledge_base: kb,
        finishedAt: nowIso(),
      })
    );

    await setStatus(store, jobId, {
      status: "succeeded",
      step: "done",
      progress: 1,
      finishedAt: nowIso(),
    });

    return json({ ok: true }, { status: 202 });
  } catch (e) {
    if (jobId) {
      try {
        await setStatus(store, jobId, {
          status: "failed",
          step: "failed",
          progress: 1,
          error: shortErr(e),
          finishedAt: nowIso(),
        });
      } catch {}
    }
    return err(shortErr(e), { status: 500 });
  }
};
