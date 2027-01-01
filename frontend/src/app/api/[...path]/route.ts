import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

function getBackendOrigin(): string {
  const raw =
    process.env.BACKEND_INTERNAL_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://127.0.0.1:8000";
  return raw.replace(/\/+$/, "");
}

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailers",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
]);

async function proxyRequest(
  req: NextRequest,
  context: { params: { path?: string[] } }
): Promise<NextResponse> {
  const segments = context.params.path ?? [];
  const targetUrl = `${getBackendOrigin()}/${segments.map(encodeURIComponent).join("/")}${
    req.nextUrl.search
  }`;

  const headers = new Headers();
  req.headers.forEach((value, key) => {
    if (!HOP_BY_HOP.has(key.toLowerCase())) {
      headers.set(key, value);
    }
  });

  const hasBody = !["GET", "HEAD"].includes(req.method);
  const body = hasBody ? await req.arrayBuffer() : undefined;

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method: req.method,
      headers,
      body: body && body.byteLength > 0 ? body : undefined,
      cache: "no-store",
      redirect: "manual",
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Backend unreachable";
    return NextResponse.json(
      { detail: `GatiMetric API is currently offline (${msg}).` },
      { status: 503 }
    );
  }

  const resHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    const low = key.toLowerCase();
    if (!HOP_BY_HOP.has(low) && low !== "content-encoding") {
      resHeaders.append(key, value);
    }
  });

  // Preserve multiple Set-Cookie headers cleanly if present.
  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [];
  if (setCookies.length > 0) {
    resHeaders.delete("set-cookie");
    for (const sc of setCookies) {
      resHeaders.append("set-cookie", sc);
    }
  }

  const data = await upstream.arrayBuffer();
  return new NextResponse(data, {
    status: upstream.status,
    headers: resHeaders,
  });
}

export async function GET(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
export async function POST(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
export async function PUT(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
export async function PATCH(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
export async function DELETE(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
export async function OPTIONS(req: NextRequest, ctx: { params: { path?: string[] } }) {
  return proxyRequest(req, ctx);
}
