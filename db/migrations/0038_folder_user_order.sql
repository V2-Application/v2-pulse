-- 16-Dec-2026 (user: "option to move folders up and down"): marks folders whose place among their siblings was set by a
-- person in the library. Several start-up seeds (ro_layout, rs_subjects, rp_dept, sopchk ...) write sort_order from code
-- at every restart; seed.run keeps the order of any sibling group that has this mark.
alter table nav.folder add column if not exists user_ordered boolean not null default false;
