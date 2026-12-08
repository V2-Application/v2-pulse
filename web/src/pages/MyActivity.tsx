import { useInfiniteQuery } from "@tanstack/react-query";
import { logs } from "../api/endpoints";
import { ActivityList, type ActivityRow } from "../components/Activity";
import { Card, ErrorState, PageHeader, Spinner } from "../components/ui";
import { useI18n } from "../i18n";

export default function MyActivityPage() {
  const { t } = useI18n();
  const q = useInfiniteQuery({
    queryKey: ["my-activity"],
    queryFn: ({ pageParam }) => logs.myActivity(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (l) => l.next_cursor ?? undefined,
  });
  const rows = (q.data?.pages.flatMap((p) => p.data) ?? []) as ActivityRow[];
  return (
    <div>
      <PageHeader title={t("shell.activity")} subtitle="Everything you did and opened in V2Pulse. Administrators can see this log too." />
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && (
        <Card>
          <ActivityList rows={rows} />
        </Card>
      )}
      {q.hasNextPage && (
        <button className="btn mt-3" onClick={() => q.fetchNextPage()} disabled={q.isFetchingNextPage}>
          {t("common.load_more")}
        </button>
      )}
    </div>
  );
}
