set client_encoding = 'UTF8';
-- SCM > LOG-OPS > REPORTS > FLEET MANAGEMENT, One liner column: DRIVER SOP (HINDI) - ONE LINER, 29-Dec-2026 (V64150).
-- A plain link to the public PDF in Cloudflare R2 (bucket scm, key fleet-management/Driver_SOP_Hindi.pdf): one click opens it in
-- a new tab (user: "it should direct open on click"). A link REPORT to another site stops at the "External report" card first.
-- "ONE LINER" must stay in the title: it puts a plain link in the One liner column (nav.item.matrix is not sent for links).
-- New version of the SOP: upload it over the same key, the link stays the same.
-- Run by hand. Safe to re-run.
-- Undo: delete from nav.item where url = 'https://pub-e089280a32b24f03916b649d854b17d8.r2.dev/fleet-management/Driver_SOP_Hindi.pdf';
begin;
do $$
declare
  fid  uuid := '6757d50d-4d5b-4cea-8b2e-4831c895ee45';
  pdf  text := 'https://pub-e089280a32b24f03916b649d854b17d8.r2.dev/fleet-management/Driver_SOP_Hindi.pdf';
begin
  -- the earlier version of this entry, a link report
  delete from nav.item where report_id = (select id from rpt.report where code = 'scm-fleet-driver-sop');
  delete from rpt.report where code = 'scm-fleet-driver-sop';
  if not exists (select 1 from nav.item i where i.folder_id = fid and i.url = pdf) then
    insert into nav.item (folder_id, kind, url, title, sort_order, matrix)
    values (fid, 'link', pdf, 'DRIVER SOP (HINDI) - ONE LINER', 100, 'report_one');
  end if;
end $$;
commit;
