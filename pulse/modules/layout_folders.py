"""Retail Support > PLANNING > LAYOUT with three empty sub-folders (19-Nov-2026; the folder was Retail Operations > RETAIL PLANNING
until 15-Dec-2026, moved by rs_subjects.py with its id kept).

Run at every start from hero_catalog.seed; idempotent (a folder of the same name under the same parent is reused).
"""

RETAIL_PLANNING = '25f31501-04d8-4649-b6ec-bd97ede0d9d5'

SQL = """
do $do$
declare
  rp   nav.folder%rowtype;
  lay  nav.folder%rowtype;
  nm   text;
  n    int := 0;
  fid  uuid;
begin
  select * into rp from nav.folder where id = '""" + RETAIL_PLANNING + """';
  if not found then return; end if;

  select * into lay from nav.folder
   where tree = rp.tree and section = rp.section and parent_id = rp.id and lower(name) = 'layout' and not is_archived
   order by created_at limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, rp.tree, rp.section, rp.id, 'LAYOUT', '', rp.path || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder where tree = rp.tree and section = rp.section and parent_id = rp.id))
    returning * into lay;
  end if;

  foreach nm in array array['LAYOUT VS INSTD', 'PAN-INDIA INST VS BGT FIX', 'INSTALLED VS ALLOCATION'] loop
    n := n + 1;
    if not exists (select 1 from nav.folder where tree = lay.tree and section = lay.section and parent_id = lay.id
                     and lower(name) = lower(nm) and not is_archived) then
      fid := gen_random_uuid();
      insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
      values (fid, lay.tree, lay.section, lay.id, nm, '', lay.path || fid || '/', 10 * n);
    end if;
  end loop;
end $do$;
"""


def seed(cur, rid=None):
    cur.execute(SQL)
