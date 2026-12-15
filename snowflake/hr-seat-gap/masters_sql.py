"""Shared by the hr-seat-gap generators (build_naps.py, build_att.py): the V2Pulse deploy SQL that registers a gap report as a
master over its Snowflake view and files it in Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) (Gap · Detailed: GAP in the
title). Settings as the other HR gap masters (hr-mngmt-gap-report): central, no role list, not store-scoped, internal.
A master that already exists as a hidden test draft (status 'draft', admins only) is switched to live. Idempotent."""
import json

FOLDER = "01-PAN INDIA SUPPORT (KHUSHAL KUMAR)"


def columns_json(cols, searchable=(), key=()):
    """cols: [(name, label, type)] -> the master's columns JSON, one column per line."""
    out = [{"name": c, "label": l, "type": t, "key": c in key, "searchable": c in searchable,
            "filterable": t != "datetime", "hidden": c == "LAST_REFRESHED"} for c, l, t in cols]
    return ",\n            ".join(json.dumps(c) for c in out)


def master_block(code, title, view, cols, description, tags, sort, searchable=(), key=()):
    """One DO block: upsert master `code` (live) and file it in FOLDER once."""
    q = lambda s: s.replace("'", "''")
    return """do $$
declare
  fld  nav.folder%%rowtype;
  mid  uuid;
begin
  select * into fld from nav.folder
   where section = 'reports' and tree = 'custom:retailsupport' and parent_id is null and name = '%(folder)s' and not is_archived;
  if not found then raise exception 'Retail Support > %(folder)s not found'; end if;

  insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns, default_sort,
                          scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)
  values ('%(code)s', '%(title)s',
          '%(desc)s',
          'central', null, 'Retail Support / Data Platform', '%(view)s',
          $json$[
            %(js)s
          ]$json$::jsonb,
          '%(sort)s', null, 'internal',
          'From V2 Parivar HRMS (BRONZE.HRMS_*, synced daily); the view reads it live.', 'live', '{}',
          array[%(tags)s], 900)
  on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    columns = excluded.columns, default_sort = excluded.default_sort, refresh_note = excluded.refresh_note, tags = excluded.tags,
    status = 'live', updated_at = now()
  returning id into mid;

  if not exists (select 1 from nav.item where folder_id = fld.id and master_id = mid) then
    insert into nav.item (folder_id, kind, master_id, title, sort_order)
    values (fld.id, 'master', mid, '%(title)s', (select coalesce(max(sort_order), 0) + 10 from nav.item where folder_id = fld.id));
  end if;
end $$;
""" % dict(folder=FOLDER, code=code, title=q(title), desc=q(description), view=view, sort=sort,
           js=columns_json(cols, searchable, key), tags=", ".join("'%s'" % q(t) for t in tags))


def check_sql(codes):
    return """
select f.name as folder, i.kind, i.title, m.code, m.status, m.source_object
  from nav.item i join nav.folder f on f.id = i.folder_id join mst.master m on m.id = i.master_id
 where m.code in (%s);
""" % ", ".join("'%s'" % c for c in codes)
