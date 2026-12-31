-- 31-Dec-2026 (Finance, Dhyanu): FINANCE > COMMANDMENTS gets ABP too, first, as in B&M > COMMANDMENTS.
-- User: "have the ABP folder there too" (0085 left it out on the user's earlier word).
-- * One empty folder ABP in FINANCE > COMMANDMENTS, before MASTERS (sort_order 5; 0085 numbered MASTERS..SOP 10..100).
-- * Only the dept:FINANCE reports tree is written. Safe to re-run: an ABP folder already there is kept as it is.
do $$
declare
  t      constant text := 'dept:FINANCE';
  cmd_id uuid;
  cmd_p  text;
  fid    uuid := gen_random_uuid();
begin
  select id, path into cmd_id, cmd_p from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'commandments' and not is_archived;
  if cmd_id is null then
    raise notice 'no FINANCE > COMMANDMENTS folder, nothing done';
    return;
  end if;
  if exists (select 1 from nav.folder where section = 'reports' and tree = t and parent_id = cmd_id
               and lower(btrim(name)) = 'abp' and not is_archived) then
    return;
  end if;
  insert into nav.folder (id, section, tree, parent_id, name, path, sort_order)
  values (fid, 'reports', t, cmd_id, 'ABP', cmd_p || fid || '/', 5);
end $$;
