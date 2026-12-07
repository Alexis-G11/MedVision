-- MedVision AI — typed inference results (safety blueprint §4.1)
-- Run in Supabase SQL Editor after the earlier migrations. Safe to re-run.

alter table public.analyses
  add column if not exists output_status text not null default 'result_available',
  add column if not exists status_reasons jsonb not null default '[]'::jsonb,
  add column if not exists inference_details jsonb not null default '{}'::jsonb;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'analyses_output_status_check') then
    alter table public.analyses
      add constraint analyses_output_status_check
      check (output_status in ('result_available', 'unable_to_assess'));
  end if;
end $$;

create index if not exists analyses_user_output_status_idx on public.analyses (user_id, output_status);
