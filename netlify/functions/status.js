import { getStore } from "@netlify/blobs";

import { err, json, requireAccess } from "./lib.js";


export default async (req) => {
  if (req.method !== "GET") return err("Method not allowed", { status: 405 });

  const deny = requireAccess(req);
  if (deny) return deny;

  const url = new URL(req.url);
  const jobId = (url.searchParams.get("jobId") || "").trim();
  if (!jobId) return err("Missing jobId", { status: 400 });

  const store = getStore("v2t");
  const raw = await store.get(`job:${jobId}:status`, { type: "text" });
  if (!raw) return err("Job not found", { status: 404 });

  return json(JSON.parse(raw));
};
