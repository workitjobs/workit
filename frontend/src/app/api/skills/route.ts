import { apiGet } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

/**
 * GET /api/skills: WorkIt's skills list for the entry editor's Tools field
 * (KAN-894, `(seeker)/experiences/skill-catalog.ts`), the API's
 * `GET /skills/catalog` with the student's token. A route handler, not a
 * server action: Next runs a client's actions one at a time, and this read
 * would wait behind the form's saves. It passes the API's Cache-Control on
 * (private, a day), so the browser asks again only the next day.
 */
export async function GET() {
  const token = await getAccessToken();
  if (!token) return Response.json({ skills: [] }, { status: 401 });
  const res = await apiGet("/skills/catalog", token).catch(() => null);
  if (!res?.ok) return Response.json({ skills: [] }, { status: res?.status ?? 502 });
  return Response.json(await res.json(), {
    headers: { "Cache-Control": res.headers.get("cache-control") ?? "private, max-age=86400" },
  });
}
