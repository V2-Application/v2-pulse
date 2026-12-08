-- 08-Dec-2026 READ ONLY: what the MDM > GAP REPORT links open, and V21239's permissions
\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select f.id, f.tree, f.name, f.audience_roles from nav.folder f
 where f.section='reports' and f.tree like 'custom:%' and upper(f.name)='GAP REPORT' and not f.is_archived;
select sub.name folder, coalesce(r.code,'-') code, r.kind, r.matrix, r.status, r.audience_roles, coalesce(r.url, r.file_path, r.portal_code, i.url) target
  from nav.folder g join nav.folder sub on sub.path like g.path||'%' and not sub.is_archived
  join nav.item i on i.folder_id = sub.id left join rpt.report r on r.id = i.report_id
 where g.section='reports' and g.tree like 'custom:%' and upper(g.name)='GAP REPORT' and not g.is_archived
 order by sub.path, i.sort_order;
select u.emp_code, array_agg(distinct ur.role_code) roles,
       array(select distinct unnest(ro.permissions) from iam.user_role ur2 join iam.role ro on ro.code=ur2.role_code where ur2.user_id=u.id order by 1) perms
  from iam.users u join iam.user_role ur on ur.user_id=u.id where u.emp_code='V21239' group by u.id, u.emp_code;
select ts, action, object_id, left(coalesce(detail::text,''),200) from audit.action a join iam.users u on u.id=a.user_id
 where u.emp_code='V21239' and ts > now()-interval '3 days' order by ts desc limit 40;
