-- 23-Nov-2026: sign-ins never time out (they end on Sign out or when an administrator ends them), and the installed
-- app and the browser keep separate sign-ins so an administrator can end either one (pulse/auth/sessions.py).
alter table iam.session add column if not exists channel text not null default 'browser';
alter table iam.session drop constraint if exists iam_session_channel_ck;
alter table iam.session add constraint iam_session_channel_ck check (channel in ('browser', 'app'));
create index if not exists iam_session_live on iam.session (last_seen_at desc) where revoked_at is null;

-- Sign-ins that are live now are kept for good too (same 50-year horizon the code uses), so nobody is signed out by
-- the old 10-hour / 7-day limits after this release.
update iam.session
   set idle_seconds = 1576800000,
       expires_at = now() + interval '50 years',
       absolute_expires_at = now() + interval '50 years'
 where revoked_at is null and expires_at > now() and absolute_expires_at > now();
