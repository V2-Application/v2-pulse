-- 08-Dec-2026 (user: "V21239 ... same access V06781 give this user" - Gap Report one liner + detailed download).
-- Copies every active role of V06781 to V21239 as a manual grant (like Admin > Users > Grant role).
-- Nothing is removed from V21239. Undo: delete from iam.user_role where user_id = (V21239's id)
--   and source = 'manual' and reason = 'Same access as V06781 (08-Dec-2026)';
\echo '== before (both users)'
select u.emp_code, u.display_name, u.status, u.hr_department,
       array(select role_code from iam.user_role r where r.user_id = u.id
              and (r.valid_to is null or r.valid_to > now()) order by 1) as roles
  from iam.users u where upper(u.emp_code) in ('V06781', 'V21239') order by 1;

insert into iam.user_role (user_id, role_code, source, valid_to, granted_by, reason)
select t.id, s.role_code, 'manual', null, null, 'Same access as V06781 (08-Dec-2026)'
  from iam.users t
  cross join (select distinct r.role_code from iam.user_role r join iam.users u on u.id = r.user_id
               where upper(u.emp_code) = 'V06781' and (r.valid_to is null or r.valid_to > now())) s
 where upper(t.emp_code) = 'V21239'
on conflict (user_id, role_code, source) do update set valid_to = null, reason = excluded.reason;

\echo '== after (both users) - V21239 roles must include all of V06781 roles'
select u.emp_code, u.display_name,
       array(select role_code from iam.user_role r where r.user_id = u.id
              and (r.valid_to is null or r.valid_to > now()) order by 1) as roles
  from iam.users u where upper(u.emp_code) in ('V06781', 'V21239') order by 1;

\echo '== V06781 roles still missing on V21239 (should be 0 rows)'
select r.role_code from iam.user_role r join iam.users u on u.id = r.user_id
 where upper(u.emp_code) = 'V06781' and (r.valid_to is null or r.valid_to > now())
except
select r.role_code from iam.user_role r join iam.users u on u.id = r.user_id
 where upper(u.emp_code) = 'V21239' and (r.valid_to is null or r.valid_to > now());
