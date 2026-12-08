import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { admin } from "../../api/endpoints";
import { Badge, Empty, ErrorState, Spinner, TableWrap } from "../../components/ui";
import { fmtAgo } from "../../lib/format";

export default function UsersAdmin() {
  const [q, setQ] = useState("");
  const [dq, setDq] = useState("");
  const [status, setStatus] = useState("active");
  useEffect(() => {
    const id = setTimeout(() => setDq(q.trim()), 300);
    return () => clearTimeout(id);
  }, [q]);

  const r = useInfiniteQuery({
    queryKey: ["admin-users", dq, status],
    queryFn: ({ pageParam }) => admin.users({ q: dq, status, cursor: pageParam, limit: 50 }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const rows = r.data?.pages.flatMap((p) => p.data) ?? [];

  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-3">
        <input className="input max-w-sm" type="search" placeholder="Name, employee code or email" aria-label="Search users" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="select w-40" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="left">Left</option>
          <option value="">All</option>
        </select>
      </div>
      {r.isLoading && <Spinner />}
      {r.isError && <ErrorState error={r.error} onRetry={() => r.refetch()} />}
      {r.isSuccess && rows.length === 0 && <Empty />}
      {rows.length > 0 && (
        <TableWrap>
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Employee</th>
                <th scope="col">Designation</th>
                <th scope="col">Department</th>
                <th scope="col">Location</th>
                <th scope="col">Roles</th>
                <th scope="col">Status</th>
                <th scope="col">Last sign-in</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((u) => (
                <tr key={u.id}>
                  <td>
                    <Link to={`/admin/users/${u.id}`} className="font-semibold">
                      {u.display_name}
                    </Link>
                    <div className="text-xs muted">
                      {u.emp_code}
                      {u.email ? ` · ${u.email}` : ""}
                    </div>
                  </td>
                  <td className="text-[13px]">{u.designation || "—"}</td>
                  <td className="text-[13px]">{u.department || "—"}</td>
                  <td className="whitespace-nowrap">{u.location_code || "—"}</td>
                  <td className="text-xs">{u.roles.join(", ") || "—"}</td>
                  <td>
                    <Badge tone={u.status === "active" ? "ok" : u.status === "suspended" ? "warn" : "muted"}>{u.status}</Badge>
                  </td>
                  <td className="text-xs whitespace-nowrap">{u.last_login_at ? fmtAgo(u.last_login_at) : "Never"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      )}
      {r.hasNextPage && (
        <button className="btn mt-3" onClick={() => r.fetchNextPage()} disabled={r.isFetchingNextPage}>
          Load more
        </button>
      )}
    </div>
  );
}
