import { NextRequest } from "next/server"

const maximumBodyBytes = 6 * 1024 * 1024

async function proxy(request: NextRequest, context: { params: Promise<{ segments: string[] }> }) {
  if (request.method === "POST") {
    const origin = request.headers.get("origin")
    const host = request.headers.get("host")
    const forwardedHost = request.headers.get("x-forwarded-host")
    if (origin) {
      let originHost: string
      try {
        originHost = new URL(origin).host
      } catch {
        return Response.json({ detail: "Invalid request origin." }, { status: 403 })
      }
      if (originHost !== host && originHost !== forwardedHost) {
        return Response.json({ detail: "Cross-origin changes are disabled." }, { status: 403 })
      }
    }
  }

  const { segments } = await context.params
  if (!segments.every((segment) => /^[a-zA-Z0-9_-]+$/.test(segment))) {
    return Response.json({ detail: "Invalid API path." }, { status: 404 })
  }

  const upstream = new URL(`/api/v1/${segments.join("/")}`, process.env.BACKEND_URL ?? "http://127.0.0.1:8008")
  upstream.search = request.nextUrl.search
  const headers = new Headers()
  const contentType = request.headers.get("content-type")
  if (contentType) headers.set("content-type", contentType)
  const sandbox = request.cookies.get("ledgerguard_demo")?.value
  if (sandbox && /^[A-Za-z0-9_-]+$/.test(sandbox)) headers.set("cookie", `ledgerguard_demo=${sandbox}`)

  const chunks: Uint8Array[] = []
  let length = 0
  if (request.method === "POST" && request.body) {
    const reader = request.body.getReader()
    try {
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        length += value.length
        if (length > maximumBodyBytes) {
          await reader.cancel()
          return Response.json({ detail: "Request exceeds the demo upload limit." }, { status: 413 })
        }
        chunks.push(value)
      }
    } finally {
      reader.releaseLock()
    }
  }

  try {
    const result = await fetch(upstream, {
      method: request.method,
      headers,
      body: length ? Buffer.concat(chunks, length) : undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(30_000),
    })
    const outgoing = new Headers({ "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" })
    for (const key of ["content-type", "content-disposition", "retry-after"]) {
      const value = result.headers.get(key)
      if (value) outgoing.set(key, value)
    }
    for (const cookie of result.headers.getSetCookie()) outgoing.append("set-cookie", cookie)
    return new Response(result.body, { headers: outgoing, status: result.status })
  } catch {
    return Response.json({ detail: "The financial operations API is unavailable. Please retry." }, { status: 503 })
  }
}

export { proxy as GET, proxy as POST }
