import type { NextRequest } from "next/server";

const allowed = /^(?:health|suggestions|search|catalog|products\/[\w-]{1,64}|inspect|replays|replays\/[\da-f-]{36}\/(?:analytics|export)|experiments|regressions|release|coverage(?:\/export)?)$/;

export async function GET(request: NextRequest, context: RouteContext<"/api/intent/[...path]">) {
  const path = (await context.params).path.join("/");
  if (!allowed.test(path)) return Response.json({ detail: "Route unavailable." }, { status: 404 });
  try {
    const response = await fetch(`http://127.0.0.1:3210/v1/${path}${request.nextUrl.search}`, {
      cache: "no-store", signal: AbortSignal.timeout(20_000),
      headers: { cookie: request.headers.get("cookie") ?? "" },
    });
    const headers = new Headers({ "Cache-Control": "no-store" });
    for (const name of ["content-type", "content-disposition", "set-cookie"]) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(response.body, { status: response.status, headers });
  } catch {
    return Response.json({ detail: "The local search service is unavailable." }, { status: 503 });
  }
}

export async function POST(request: NextRequest, context: RouteContext<"/api/intent/[...path]">) {
  const path = (await context.params).path.join("/");
  if (path !== "catalog/import") return Response.json({ detail: "Route unavailable." }, { status: 404 });
  if (!["http://127.0.0.1:3200", "http://localhost:3200"].includes(request.headers.get("origin") ?? "")) {
    return Response.json({ detail: "Use the local INTENT workspace to upload products." }, { status: 403 });
  }
  const size = Number(request.headers.get("content-length"));
  if (!size || size < 0 || size > 1048576) return Response.json({ detail: "CSV uploads must be at most 1 MB." }, { status: 413 });
  try {
    const response = await fetch("http://127.0.0.1:3210/v1/catalog/import", {
      method: "POST", signal: AbortSignal.timeout(20_000),
      headers: { authorization: request.headers.get("authorization") ?? "", "content-type": "text/csv" },
      body: await request.arrayBuffer(),
    });
    return new Response(response.body, { status: response.status, headers: { "content-type": "application/json" } });
  } catch {
    return Response.json({ detail: "The local catalog service is unavailable." }, { status: 503 });
  }
}
