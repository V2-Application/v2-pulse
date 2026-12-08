import { useQuery } from "@tanstack/react-query";
import { admin, unwrap } from "../api/endpoints";
import type { Role } from "../api/types";

// Used when the editor cannot read /admin/roles (folder editors are not always admins).
const FALLBACK = [
  "PORTAL_ADMIN", "PLATFORM", "EXEC", "ZONAL_HEAD", "REGIONAL_HEAD", "AREA_MGR", "STORE_MGR", "STORE_STAFF", "HO_STAFF",
  "WH_OPS", "MERCH", "SOURCING", "HR", "FINANCE", "IT_ADMIN", "MIS_CENTRAL", "DEPT_MIS_OWNER",
].map((code) => ({ code }));

export function useRoleOptions(): { code: string; name?: string }[] {
  const q = useQuery({
    queryKey: ["admin-roles"],
    queryFn: admin.roles,
    retry: false,
    staleTime: 10 * 60_000,
  });
  const roles = q.data ? (unwrap<Role[]>(q.data).data as Role[]) : null;
  return roles?.length ? roles.map((r) => ({ code: r.code, name: r.name })) : FALLBACK;
}
