-- 08-Dec-2026 (user: "V21239 same access as V06781"). Roles were already identical (HO_STAFF, SOURCING),
-- so this copies V06781's DATA SCOPE (iam.scope_grant org nodes) and data-class grants to V21239.
-- Nothing is removed. Undo: delete from iam.scope_grant / iam.data_class_grant where user_id = (V21239's id)
--   and reason = 'Same access as V06781 (08-Dec-2026)';
\echo '== scope grants before'
select u.emp_code, n.node_type, n.code, n.name, sg.source, sg.valid_to
  from iam.scope_grant sg join iam.users u on u.id = sg.user_id join iam.org_node n on n.id = sg.node_id
 where upper(u.emp_code) in ('V06781', 'V21239') and (sg.valid_to is null or sg.valid_to > now()) order by 1, 2, 3;
\echo '== data class grants before'
select u.emp_code, d.data_class from iam.data_class_grant d join iam.users u on u.id = d.user_id
 where upper(u.emp_code) in ('V06781', 'V21239') and (d.valid_to is null or d.valid_to > now()) order by 1, 2;

insert into iam.scope_grant (user_id, node_id, source, valid_to, granted_by, reason)
select t.id, s.node_id, 'manual', null, null, 'Same access as V06781 (08-Dec-2026)'
  from iam.users t
  cross join (select distinct sg.node_id from iam.scope_grant sg join iam.users u on u.id = sg.user_id
               where upper(u.emp_code) = 'V06781' and (sg.valid_to is null or sg.valid_to > now())) s
 where upper(t.emp_code) = 'V21239'
on conflict (user_id, node_id, source) do update set valid_to = null, reason = excluded.reason;

insert into iam.data_class_grant (user_id, data_class, valid_to, granted_by, reason)
select t.id, s.data_class, null, null, 'Same access as V06781 (08-Dec-2026)'
  from iam.users t
  cross join (select distinct d.data_class from iam.data_class_grant d join iam.users u on u.id = d.user_id
               where upper(u.emp_code) = 'V06781' and (d.valid_to is null or d.valid_to > now())) s
 where upper(t.emp_code) = 'V21239'
on conflict (user_id, data_class) do update set valid_to = null, reason = excluded.reason;

\echo '== V06781 scope nodes still missing on V21239 (should be 0 rows)'
select sg.node_id from iam.scope_grant sg join iam.users u on u.id = sg.user_id
 where upper(u.emp_code) = 'V06781' and (sg.valid_to is null or sg.valid_to > now())
except
select sg.node_id from iam.scope_grant sg join iam.users u on u.id = sg.user_id
 where upper(u.emp_code) = 'V21239' and (sg.valid_to is null or sg.valid_to > now());

\echo '== home org node of both users'
select u.emp_code, u.hr_department, h.code home_node, dn.code dept_node from iam.users u left join iam.org_node h on h.id = u.home_node_id left join iam.org_node dn on dn.id = u.dept_node_id where upper(u.emp_code) in ('V06781', 'V21239') order by 1;

