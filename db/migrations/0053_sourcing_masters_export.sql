-- 23-Dec-2026 (V60755): every Sourcing user may download master reports (Export button on /masters/view/...),
-- e.g. MARGIN GAP - HIGH (mdm-pog-margin-high); asked for V06164 Abhishek Khemka, then "Add in all sourcing users".
-- SOURCING is a customised role (admins edited it), so roles.py defaults do not reach it: add the permission once here.
-- Only masters they can already open; no admin rights. An admin can take it away again in Admin > Roles (this runs once).
update iam.role
   set permissions = array_append(permissions, 'masters.export'), updated_at = now()
 where code = 'SOURCING' and not ('masters.export' = any(permissions));
