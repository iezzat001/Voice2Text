import Busboy from "busboy";
import { randomUUID } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Readable } from "node:stream";
import { execFile } from "node:child_process";
import { promisify } from "node:util";

import ffmpegPath from "ffmpeg-static";


const execFileAsync = promisify(execFile);

export const MAX_UPLOAD_BYTES = 6 * 1024 * 1024;


export function json(data, { status = 200, headers = {} } = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      ...headers,
    },
  });
}


export function err(message, { status = 400, code } = {}) {
  return json({ error: message, code }, { status });
}


export function nowIso() {
  return new Date().toISOString();
}


export function newJobId() {
  return randomUUID().replaceAll("-", "");
}


export function readAccessCode(req) {
  return (req.headers.get("x-access-code") || "").trim();
}


export function requireAccess(req) {
  const required = (process.env.V2T_ACCESS_CODE || "").trim();
  if (!required) return null;
  const given = readAccessCode(req);
  if (!given || given !== required) return err("Unauthorized", { status: 401 });
  return null;
}


export async function parseMultipart(req, { maxBytes = MAX_UPLOAD_BYTES } = {}) {
  const contentType = req.headers.get("content-type") || "";
  if (!contentType.toLowerCase().includes("multipart/form-data")) {
    throw Object.assign(new Error("Expected multipart/form-data"), { status: 415 });
  }

  const bodyBuf = Buffer.from(await req.arrayBuffer());
  if (bodyBuf.length > maxBytes * 2) {
    // body includes headers/boundary overhead; still reject if it looks huge
    throw Object.assign(new Error("Upload too large"), { status: 413 });
  }

  const bb = Busboy({
    headers: {
      "content-type": contentType,
    },
  });

  const fields = {};
  let file = null;

  await new Promise((resolve, reject) => {
    bb.on("field", (name, val) => {
      fields[name] = val;
    });

    bb.on("file", (name, stream, info) => {
      if (name !== "file") {
        stream.resume();
        return;
      }

      const chunks = [];
      let total = 0;

      stream.on("data", (d) => {
        total += d.length;
        if (total > maxBytes) {
          stream.unpipe();
          stream.resume();
          reject(Object.assign(new Error("Upload too large (max 6MB)"), { status: 413 }));
          return;
        }
        chunks.push(d);
      });

      stream.on("limit", () => {
        reject(Object.assign(new Error("Upload too large (max 6MB)"), { status: 413 }));
      });

      stream.on("end", () => {
        file = {
          fieldName: name,
          filename: info?.filename || "upload",
          mimeType: info?.mimeType || "application/octet-stream",
          bytes: Buffer.concat(chunks),
        };
      });
    });

    bb.on("error", reject);
    bb.on("finish", resolve);

    bb.end(bodyBuf);
  });

  if (!file || !file.bytes || !file.bytes.length) {
    throw Object.assign(new Error("Missing file"), { status: 400 });
  }

  return { fields, file };
}


export function safeBaseName(filename) {
  const base = path.basename(filename || "upload");
  const cleaned = base.replace(/[^a-zA-Z0-9._-]/g, "_");
  return cleaned || "upload";
}


export function tmpPath(name) {
  return path.join(os.tmpdir(), name);
}


export async function runFfmpeg(args) {
  if (!ffmpegPath) throw new Error("ffmpeg binary not available");
  try {
    await execFileAsync(ffmpegPath, args, { timeout: 14 * 60 * 1000 });
  } catch (e) {
    const stderr = e?.stderr ? String(e.stderr) : "";
    throw new Error(`ffmpeg failed${stderr ? `: ${stderr.trim()}` : ""}`);
  }
}


export async function extractAudioToMp3(inputPath, outputMp3Path) {
  await runFfmpeg([
    "-y",
    "-i",
    inputPath,
    "-vn",
    "-acodec",
    "libmp3lame",
    "-q:a",
    "4",
    outputMp3Path,
  ]);
}


export function splitText(text, { maxChars = 12000, overlap = 400 } = {}) {
  const t = String(text || "").trim();
  if (t.length <= maxChars) return [t];
  const parts = [];
  let i = 0;
  while (i < t.length) {
    const j = Math.min(t.length, i + maxChars);
    parts.push(t.slice(i, j));
    if (j === t.length) break;
    i = Math.max(0, j - overlap);
  }
  return parts;
}


export async function transcribeWithWhisper(openai, audioPath, { language } = {}) {
  const stream = fs.createReadStream(audioPath);
  const resp = await openai.audio.transcriptions.create({
    file: stream,
    model: "whisper-1",
    response_format: "text",
    language: language || undefined,
  });
  if (typeof resp === "string") return resp;
  if (resp && typeof resp === "object" && "text" in resp) return String(resp.text || "");
  return String(resp || "");
}


export async function chatCompletion(openai, { model, messages, maxTokens }) {
  const resp = await openai.chat.completions.create({
    model,
    temperature: 0.2,
    messages,
    max_tokens: maxTokens,
  });
  return (resp?.choices?.[0]?.message?.content || "").trim();
}


export async function summarizeToKb(openai, transcriptText, { title, sourceFilename, languageHint } = {}) {
  const model = process.env.OPENAI_SUMMARY_MODEL || "gpt-4o-mini";

  const system =
    "You are an expert note-taker. Convert a raw transcript into a structured Markdown knowledge base. " +
    "Do not invent facts; if something is unclear, write 'Unknown'. Keep it detailed but clean.";

  const chunks = splitText(transcriptText, { maxChars: 12000, overlap: 400 });
  const safeTitle = title || "Meeting";
  const langLine = (languageHint || "").trim() || "auto";
  const src = sourceFilename || "upload";

  if (chunks.length === 1) {
    const prompt =
      `Title: ${safeTitle}\n` +
      `Source file: ${src}\n` +
      `Language hint: ${langLine}\n\n` +
      `Transcript:\n\n${chunks[0]}\n\n` +
      "Write a Markdown document in this exact structure:\n" +
      `# ${safeTitle} Knowledge Base\n\n` +
      "## Session Overview\n" +
      "**Date:** Unknown\n" +
      "**Participants:** Unknown (label as Speaker 1 / Speaker 2 / ...)\n" +
      "**Focus:** <one line>\n\n" +
      "---\n\n" +
      "## Key Themes\n" +
      "## Detailed Notes\n" +
      "## Action Items\n" +
      "## Decisions\n" +
      "## Open Questions\n" +
      "## Key Quotes\n";

    return chatCompletion(openai, {
      model,
      maxTokens: 2000,
      messages: [
        { role: "system", content: system },
        { role: "user", content: prompt },
      ],
    });
  }

  const partials = [];
  for (let i = 0; i < chunks.length; i++) {
    const prompt =
      `Title: ${safeTitle}\n` +
      `Source file: ${src}\n` +
      `Part ${i + 1}/${chunks.length}:\n\n` +
      `${chunks[i]}\n\n` +
      "Produce detailed notes in Markdown using EXACT headings:\n" +
      "### Topics\n" +
      "### Key Facts\n" +
      "### Action Items\n" +
      "### Decisions\n" +
      "### Open Questions\n" +
      "### Notable Quotes (use >)\n";

    partials.push(
      await chatCompletion(openai, {
        model,
        maxTokens: 900,
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
      })
    );
  }

  const mergedPrompt =
    `Title: ${safeTitle}\n` +
    `Source file: ${src}\n` +
    `Language hint: ${langLine}\n\n` +
    "Merge these partial notes into ONE final knowledge base.\n\n" +
    partials.map((p) => `---\n\n${p}`).join("\n\n") +
    "\n\nOutput a FINAL Markdown document in this exact structure:\n" +
    `# ${safeTitle} Knowledge Base\n\n` +
    "## Session Overview\n" +
    "**Date:** Unknown\n" +
    "**Participants:** Unknown (label as Speaker 1 / Speaker 2 / ...)\n" +
    "**Focus:** <one line>\n\n" +
    "---\n\n" +
    "## Key Themes\n" +
    "## Detailed Notes\n" +
    "## Action Items\n" +
    "## Decisions\n" +
    "## Open Questions\n" +
    "## Key Quotes\n";

  return chatCompletion(openai, {
    model,
    maxTokens: 2200,
    messages: [
      { role: "system", content: system },
      { role: "user", content: mergedPrompt },
    ],
  });
}


export function shortErr(e) {
  const msg = (e && (e.message || e.toString())) ? String(e.message || e.toString()) : "Unknown error";
  return msg.length > 600 ? msg.slice(0, 600) + "…" : msg;
}
