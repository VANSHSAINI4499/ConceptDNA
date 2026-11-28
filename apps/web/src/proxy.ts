import { type NextRequest } from "next/server";
import { updateSession } from "@/lib/supabase/middleware";

export function proxy(request: NextRequest) {
  return updateSession(request);
}

export const config = {
  // `presentation` is excluded deliberately: it is a static deck in public/,
  // and without this every one of its assets would run a Supabase session
  // refresh on the edge for a page that has no user and reads no data.
  matcher: ["/((?!_next/static|_next/image|favicon.ico|presentation).*)"],
};
