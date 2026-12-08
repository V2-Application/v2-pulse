-- 08-Dec-2026 (user: "why not show here save & copy" -> "yes, also give V06781").
-- Masters viewer Save/Copy (export) needs masters.export; HO_STAFF and SOURCING do not have it.
-- 1) adds masters.export to the custom role GAP_VIEWER (gap.view + masters.export)
-- 2) grants GAP_VIEWER to V06781 (V21239 already has it)
-- Undo: update iam.role set permissions = array_remove(permissions,'masters.export') where code='GAP_VIEWER';
--       delete from iam.user_role where role_code='GAP_VIEWER' and user_id=(V06781's id);
\echo '== GAP_VIEWER before'
select code, permissions from iam.role where code = 'GAP_VIEWER';

update iam.role set permissions = array(select distinct p from unnest(permissions || array['masters.export']) p order by 1),
       updated_at = now()
 where code = 'GAP_VIEWER';

insert into iam.user_role (user_id, role_code, source, valid_to, granted_by, reason)
select u.id, 'GAP_VIEWER', 'manual', null, null, 'Gap report + masters export (08-Dec-2026)'
  from iam.users u where upper(u.emp_code) = 'V06781'
on conflict (user_id, role_code, source) do update set valid_to = null, reason = excluded.reason;

\echo '== GAP_VIEWER after + holders'
select code, permissions from iam.role where code = 'GAP_VIEWER';
select u.emp_code, u.display_name,
       exists(select 1 from iam.user_role ur join iam.role r on r.code = ur.role_code
               where ur.user_id = u.id and (ur.valid_to is null or ur.valid_to > now())
                 and 'masters.export' = any(r.permissions)) has_masters_export,
       exists(select 1 from iam.user_role ur join iam.role r on r.code = ur.role_code
               where ur.user_id = u.id and (ur.valid_to is null or ur.valid_to > now())
                 and 'gap.view' = any(r.permissions)) has_gap_view
  from iam.users u
 where u.id in (select user_id from iam.user_role where role_code = 'GAP_VIEWER') order by 1;
