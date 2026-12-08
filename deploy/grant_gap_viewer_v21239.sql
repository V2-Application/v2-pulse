-- 08-Dec-2026 (user: "give access gap report and download" for V21239).
-- gap.view = open Gap Reports AND their Excel export (modules/gap.py). Today it only
-- comes with broad roles (HO_STAFF, MERCH ...), so a one-permission custom role
-- GAP_VIEWER is created (same pattern as BM_COCKPIT, is_system = false) and granted
-- to V21239 as a manual grant, exactly like Admin > Users > Grant role does.
-- Undo: delete from iam.user_role where role_code = 'GAP_VIEWER' and user_id = (V21239's id);
\echo '== V21239 before'
select u.emp_code, u.display_name, u.status, u.hr_department,
       array(select role_code from iam.user_role r where r.user_id = u.id
              and (r.valid_to is null or r.valid_to > now()) order by 1) as roles
  from iam.users u where upper(u.emp_code) = 'V21239';

insert into iam.role (code, name, description, permissions, is_system)
values ('GAP_VIEWER', 'Gap Reports viewer', 'Open Gap Reports and download them to Excel (gap.view only)',
        array['gap.view'], false)
on conflict (code) do nothing;

insert into iam.user_role (user_id, role_code, source, valid_to, granted_by, reason)
select u.id, 'GAP_VIEWER', 'manual', null, null, 'Gap report view + download (08-Dec-2026)'
  from iam.users u where upper(u.emp_code) = 'V21239'
on conflict (user_id, role_code, source) do update set valid_to = null, reason = excluded.reason;

\echo '== V21239 after'
select u.emp_code, u.display_name,
       array(select role_code from iam.user_role r where r.user_id = u.id
              and (r.valid_to is null or r.valid_to > now()) order by 1) as roles,
       exists(select 1 from iam.user_role ur join iam.role r on r.code = ur.role_code
               where ur.user_id = u.id and (ur.valid_to is null or ur.valid_to > now())
                 and 'gap.view' = any(r.permissions)) as has_gap_view
  from iam.users u where upper(u.emp_code) = 'V21239';
