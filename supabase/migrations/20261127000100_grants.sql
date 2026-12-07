-- MedVision AI — table privileges
-- Newer Supabase projects do not grant table access to API roles automatically.
-- The backend uses the secret key, which runs as service_role and needs full access.
-- Signed-in users (authenticated) get read access only; RLS still limits them to their own rows.

grant usage on schema public to service_role, authenticated;

grant select, insert, update, delete on
  public.profiles,
  public.analyses,
  public.notifications,
  public.assistant_conversations,
  public.assistant_messages,
  public.audit_events
to service_role;

grant usage, select on all sequences in schema public to service_role;

grant select, update on public.profiles to authenticated;
grant select on
  public.analyses,
  public.notifications,
  public.assistant_conversations,
  public.assistant_messages
to authenticated;
