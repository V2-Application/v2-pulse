"""Settings, read from environment variables prefixed PULSE_ (env.bat on the server)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PULSE_", env_file=".env", extra="ignore")

    env: str = "prod"                     # dev | prod ; dev enables the dev login (02-Dec-2026: default prod, dev must be set)
    base_url: str = "http://127.0.0.1:8881"
    port: int = 8881
    # 19-Nov-2026: V2Pulse answers only on these host names (any port); every other address (DataCenter, the
    # server IP, ...) is refused with a page pointing to canonical_url. localhost works only from the server itself.
    # Empty allowed_hosts = no host check.
    allowed_hosts: str = "v2pulse.v2retail.com"
    canonical_url: str = "http://v2pulse.v2retail.com"

    database_url: str = "postgresql://pulse_app:pulse_app@127.0.0.1:55432/pulse"
    database_owner_url: str = "postgresql://pulse_owner:pulse_owner@127.0.0.1:55432/pulse"
    db_pool_max: int = 20
    # Dashboard queries on the Pulse Mart copies get their own pool (db.query_pool), per API process. When all
    # of it is busy for db_query_wait_s seconds the click is answered by Snowflake instead (not counted as a
    # mart failure). 23-Dec-2026: 4 API processes (deploy\run-api.bat) x (20 + 6) + worker (20 + 6) + dev server
    # (20 + 6) = 156 at most; production max_connections is 500 (postgresql.auto.conf).
    db_query_pool_max: int = 6
    db_query_wait_s: float = 10

    cookie_secure: bool = False           # True once served over HTTPS
    hsts_max_age_s: int = 86400           # 02-Dec-2026: HSTS age once cookie_secure; raise to 31536000 when stable
    # 23-Nov-2026: sessions last until the user signs out or an admin ends them (Access console); the three limits
    # below apply only when this is switched off (PULSE_SESSION_NEVER_EXPIRE=false).
    session_never_expire: bool = True
    session_idle_hours: float = 10
    session_absolute_days: float = 7
    admin_session_hours: float = 4

    # Entra ID (Microsoft) sign-in for HO staff. Empty tenant/client = provider hidden.
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    entra_client_secret: str = ""

    local_login_enabled: bool = True      # break-glass employee code + password
    local_max_failures: int = 5
    local_lock_minutes: int = 15

    # V2 Parivar (HRMS) sign-in: employees use their existing Parivar employee code + password. V2Pulse
    # checks them against the Parivar login API at sign-in and NEVER stores the password. Empty URL = hidden.
    parivar_login_url: str = ""           # e.g. https://v2parivar.v2retail.com:9987/api/Auth/loginnew
    parivar_user_field: str = "empCode"   # JSON field for the employee code in the login request
    parivar_pass_field: str = "password"  # JSON field for the password
    parivar_success_field: str = ""       # optional JSON field that must be truthy on success (else any 2xx = ok)
    parivar_verify_tls: bool = True       # set false only if the HRMS TLS certificate cannot be validated yet
    parivar_timeout_s: float = 12.0

    # Network allowlist (LAN only in Phase 0). XFF is trusted only from these proxies.
    allowed_nets: str = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8,::1/128"
    trusted_proxies: str = ""
    # 21-Dec-2026: addresses many people sign in from (an office gateway / NAT). There the "20 failed sign-ins from
    # one computer" block is not applied - it blocked everyone behind the address - and only each employee code's
    # own failures count (10 in 15 minutes). Comma list of addresses or networks.
    shared_ips: str = "192.168.151.50"

    # Snowflake: V2Pulse's own service identity (reads V2RETAIL.PULSE views).
    sf_account: str = "a3121383155871-hh80816"
    sf_user: str = "PULSE_SVC"
    sf_key_path: str = r"C:\nikhil-project\v2pulse\keys\pulse_svc_rsa.p8"
    sf_role: str = "PULSE_SVC_ROLE"
    sf_warehouse: str = "COMPUTE_WH"
    sf_source_schema: str = "V2RETAIL.PULSE"   # where the curated views live

    # Snowflake: the Report Portal identity, reused by the Control Tower collector.
    ct_sf_user: str = "REPORT_PORTAL_SVC"
    ct_sf_key_path: str = r"C:\nikhil-project\v2pulse\keys\report_portal_svc_rsa.p8"
    ct_sf_role: str = "REPORT_PORTAL_SVC_ROLE"
    ct_sf_warehouse: str = "COMPUTE_WH"

    # Snowflake: MIS module (copy of the DFS / sale-plan MIS). Same PULSE_SVC user with its own role, which
    # holds the grants on the MIS sources (BRONZE day-wise facts, AKS_* masters) and the MIS warehouses.
    mis_sf_role: str = "PULSE_MIS_ROLE"
    mis_read_warehouse: str = "AKS_WH_XS"       # interactive reads (dropdowns, filter lists) - DFS SF_READ_WAREHOUSE
    mis_compute_warehouse: str = "AKS_WH_L"     # report runs, exports, loads - DFS SF_COMPUTE_WAREHOUSE
    mis_statement_timeout_s: int = 3600
    # FAST COPY (24-Dec-2026, modules/mis_fast_copy.py): added Snowflake tables kept as a DuckDB file on this server, e.g.
    # "REPORTING.T_ST_MJ_GEN_CLR"; empty = off. Memory / threads are per server process (4 API processes in production).
    fast_copy: str = ""
    fast_copy_dir: str = r"D:\V2PulseData\fast-copy"
    fast_copy_memory: str = "3GB"
    fast_copy_threads: int = 4
    mis_template_dir: str = r"D:\V2PulseData\mis-templates"   # report Excel templates (<slug>.xlsx + .meta.json)
    remark_dir: str = r"D:\V2PulseData\remarks"   # attachments of report remarks (modules/remarks.py), <yyyymm>\<uuid>.<ext>
    remark_sf_table: str = "V2RETAIL.PULSE.REPORT_REMARKS"   # Snowflake copy of the remarks (worker job remarks_sync)

    # Dump Scheduler: scheduled CSV / Excel exports to a folder per schedule.
    dump_max_concurrency: int = 2
    dump_default_timeout_min: int = 60
    dump_keep_days: int = 90              # run history and mail log
    # Failure e-mail (SMTP). Empty host = no e-mail (failures still show on the page).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_starttls: bool = True
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    dump_fail_mail_cc: str = ""           # comma list, added to every failure mail

    hr_max_deactivate_pct: float = 2.0    # HR sync refuses to mark more users as left in one run
    bootstrap_admins: str = ""            # comma list of employee codes made PORTAL_ADMIN with company scope
    pg_bin: str = r"C:\nikhil-project\v2pulse\pgsql\bin"
    backup_dir: str = r"D:\V2PulseData\backup"
    backup_keep_days: int = 14
    files_root: str = r"\\DataCenter.v2rd.com\Python\sf-daily-exports"   # kind=file reports must live under here
    portal_check_timeout_s: float = 8.0
    worker_poll_seconds: int = 20

    # 08-Dec-2026: WEAVE WISE REPORT photos (pulse/modules/weave_photo.py) = Article Creation table public.weave_wise_image,
    # read live through its Supabase REST API. The key (service role of the Article Creation project) is set in env.bat as
    # PULSE_AC_SUPABASE_KEY by the server admin, never in the repo. Empty key = the report shows no photos (no error).
    ac_supabase_url: str = "https://hgdftqswlvkspzjtlrll.supabase.co"
    ac_supabase_key: str = ""
    ac_weave_photo_base: str = "https://pub-6d446c8877b540c49d306be2eedbf3b4.r2.dev"   # public R2 host of the weave-wise-mc/ keys
    # 08-Dec-2026: public read-only list of the uploads (Article Creation Edge Function weave-wise-images, no key needed);
    # used first, the REST API with ac_supabase_key only if this is empty.
    ac_weave_photo_feed: str = "https://hgdftqswlvkspzjtlrll.supabase.co/functions/v1/weave-wise-images"
    # 08-Dec-2026: SRM PPT lookup (v2srm Edge Function ppt-lookup, public read-only): ?action=masters / ?vendor=&mc=&date=
    srm_ppt_feed: str = "https://pymdqnnwwxrgeolvgvgv.supabase.co/functions/v1/ppt-lookup"

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"


@lru_cache
def settings() -> Settings:
    return Settings()
