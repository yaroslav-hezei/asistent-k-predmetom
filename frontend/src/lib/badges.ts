import { cache } from "react";
import type { Badges } from "@/lib/api/community";
import { serverApi } from "@/lib/api/server";
import { getMe } from "@/lib/auth/me";

/**
 * The sidebar counts (`GET /badges`) of the logged-in user, once per request; null when nobody is
 * logged in or the API cannot be reached. The sidebar refreshes them in the browser on navigation.
 */
export const getBadges = cache(async (): Promise<Badges | null> => {
  if (!await getMe()) return null;
  try {
    const { data } = await (await serverApi()).GET("/badges");
    return data ?? null;
  } catch {
    return null;
  }
});
