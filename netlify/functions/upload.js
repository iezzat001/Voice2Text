import { getStore } from "@netlify/blobs";

import {
  err,
  json,
  MAX_UPLOAD_BYTES,
  newJobId,
  nowIso,
  parseMultipart,
  requireAccess,
  safeBaseName,
  shortErr,
} from "./lib.js";


export default async (req) => {
  if (req.method !== "POST") return err("Method not allowed", { status: 405 });

  const deny = requireAccess(req);
  if (deny) return deny;

  try {
    const { fields, file } = await parseMultipart(req, { maxBytes: MAX_UPLOAD_BYTES });

    const jobId = newJobId();
    const filename = safeBaseName(file.filename);
    const language = String(fields.language || "").trim();

    const store = getStore("v2t");
    await store.set(`job:${jobId}:input`, file.bytes);
    await store.set(
      `job:${jobId}:meta`,
      JSON.stringify({
        jobId,
        createdAt: nowIso(),
        filename,
        mimeType: file.mimeType,
        sizeBytes: file.bytes.length,
        language,
      })
    );
    await store.set(
      `job:${jobId}:status`,
      JSON.stringify({
        jobId,
        status: "queued",
        step: "queued",
        progress: 0,
        createdAt: nowIso(),
      })
    );

    const origin = new URL(req.url).origin;
    const accessCode = req.headers.get("x-access-code") || "";
    fetch(`${origin}/.netlify/functions/process-background`, {
      method: "POST",
      headers: {
        "content-type": "application/json; charset=utf-8",
        "x-access-code": accessCode,
      },
      body: JSON.stringify({ jobId }),
    }).catch(() => {});

    return json({ jobId });
  } catch (e) {
    const status = Number(e?.status) || 500;
    return err(shortErr(e), { status });
  }
};
