CREATE TABLE IF NOT EXISTS public.server_locations (
 profile TEXT PRIMARY KEY REFERENCES public.profiles(id),
 display_name TEXT NOT NULL DEFAULT '', country TEXT NOT NULL DEFAULT '',
 verified_at TEXT NOT NULL DEFAULT '', exit_ip TEXT NOT NULL DEFAULT '',
 evidence TEXT NOT NULL DEFAULT '', conflict BIGINT NOT NULL DEFAULT 0
);
ALTER TABLE public.server_locations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.server_locations FROM PUBLIC, anon, authenticated;
GRANT SELECT,INSERT,UPDATE,DELETE ON public.server_locations TO salvation_backend;
CREATE POLICY backend_server_locations ON public.server_locations
 FOR ALL TO salvation_backend USING (true) WITH CHECK (true);
