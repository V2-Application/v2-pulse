import { portals } from "../api/endpoints";
import type { Portal } from "../api/types";

/**
 * Open a portal in a new tab. The tab is opened synchronously (inside the click) so popup
 * blockers allow it, then pointed at the URL the API returns after recording the click.
 */
export async function openPortal(p: Portal): Promise<void> {
  const w = window.open("about:blank", "_blank");
  let url = p.url;
  try {
    const r = await portals.open(p.id);
    if (r?.url) url = r.url;
  } catch {
    /* usage logging failed; still open the portal */
  }
  if (w) {
    try {
      w.opener = null;
    } catch {
      /* ignore */
    }
    w.location.href = url;
  } else {
    window.open(url, "_blank", "noopener");
  }
}
