-- MedVision AI — initial schema
-- Run once in Supabase: Dashboard → SQL Editor → paste → Run.
-- Safe to re-run: objects are created only if missing.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------------
-- Profiles (one row per auth user)
-- ---------------------------------------------------------------------------
create table if not exists public.profiles (
  id           uuid primary key references auth.users (id) on delete cascade,
  full_name    text check (char_length(full_name) <= 120),
  role         text check (char_length(role) <= 80),
  institution  text check (char_length(institution) <= 160),
  preferences  jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name, role, institution)
  values (
    new.id,
    nullif(new.raw_user_meta_data ->> 'full_name', ''),
    nullif(new.raw_user_meta_data ->> 'role', ''),
    nullif(new.raw_user_meta_data ->> 'institution', '')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

create or replace function public.touch_updated_at()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists profiles_touch on public.profiles;
create trigger profiles_touch before update on public.profiles
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------------
-- Analyses
-- ---------------------------------------------------------------------------
create table if not exists public.analyses (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null references auth.users (id) on delete cascade,
  reference         text not null unique,
  module            text not null check (module in ('malaria', 'fracture', 'brain-tumor')),
  status            text not null default 'completed' check (status in ('completed', 'failed', 'processing')),
  predicted_label   text,
  confidence        double precision check (confidence between 0 and 1),
  probabilities     jsonb not null default '{}'::jsonb,
  threshold         double precision,
  model_name        text,
  model_version     text,
  preprocessing     jsonb not null default '{}'::jsonb,
  processing_ms     integer,
  image_path        text,
  gradcam_path      text,
  image_meta        jsonb,
  notes             text check (char_length(notes) <= 2000),
  review_status     text not null default 'unreviewed' check (review_status in ('unreviewed', 'agree', 'disagree', 'uncertain')),
  reviewer_comment  text check (char_length(reviewer_comment) <= 2000),
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);

create index if not exists analyses_user_created_idx on public.analyses (user_id, created_at desc);
create index if not exists analyses_user_module_idx on public.analyses (user_id, module);

-- ---------------------------------------------------------------------------
-- Notifications
-- ---------------------------------------------------------------------------
create table if not exists public.notifications (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users (id) on delete cascade,
  kind        text not null default 'info',
  title       text not null,
  body        text,
  link        text,
  read_at     timestamptz,
  created_at  timestamptz not null default now()
);
create index if not exists notifications_user_idx on public.notifications (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- AI assistant
-- ---------------------------------------------------------------------------
create table if not exists public.assistant_conversations (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references auth.users (id) on delete cascade,
  title        text not null default 'New conversation',
  analysis_id  uuid references public.analyses (id) on delete set null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index if not exists assistant_conversations_user_idx on public.assistant_conversations (user_id, updated_at desc);

create table if not exists public.assistant_messages (
  id               uuid primary key default gen_random_uuid(),
  conversation_id  uuid not null references public.assistant_conversations (id) on delete cascade,
  user_id          uuid not null references auth.users (id) on delete cascade,
  role             text not null check (role in ('user', 'assistant')),
  content          text not null,
  created_at       timestamptz not null default now()
);
create index if not exists assistant_messages_conversation_idx on public.assistant_messages (conversation_id, created_at);

-- ---------------------------------------------------------------------------
-- Audit trail (written by the API only)
-- ---------------------------------------------------------------------------
create table if not exists public.audit_events (
  id          bigint generated always as identity primary key,
  user_id     uuid references auth.users (id) on delete set null,
  action      text not null,
  entity      text not null,
  entity_id   text,
  meta        jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now()
);
create index if not exists audit_events_user_idx on public.audit_events (user_id, created_at desc);

-- ---------------------------------------------------------------------------
-- Row Level Security
-- The API uses the secret key (bypasses RLS) and filters by user itself.
-- These policies protect the tables if they are ever queried with a user token.
-- ---------------------------------------------------------------------------
alter table public.profiles enable row level security;
alter table public.analyses enable row level security;
alter table public.notifications enable row level security;
alter table public.assistant_conversations enable row level security;
alter table public.assistant_messages enable row level security;
alter table public.audit_events enable row level security;

drop policy if exists "profiles: own row" on public.profiles;
create policy "profiles: own row" on public.profiles
  for all to authenticated using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

drop policy if exists "analyses: read own" on public.analyses;
create policy "analyses: read own" on public.analyses
  for select to authenticated using ((select auth.uid()) = user_id);

drop policy if exists "notifications: read own" on public.notifications;
create policy "notifications: read own" on public.notifications
  for select to authenticated using ((select auth.uid()) = user_id);

drop policy if exists "conversations: read own" on public.assistant_conversations;
create policy "conversations: read own" on public.assistant_conversations
  for select to authenticated using ((select auth.uid()) = user_id);

drop policy if exists "messages: read own" on public.assistant_messages;
create policy "messages: read own" on public.assistant_messages
  for select to authenticated using ((select auth.uid()) = user_id);
-- audit_events: no policies → no access except via the secret key.

-- ---------------------------------------------------------------------------
-- Private storage bucket for submitted images and Grad-CAM overlays
-- Objects are stored as <user_id>/<analysis_id>/<file>.
-- ---------------------------------------------------------------------------
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('analysis-images', 'analysis-images', false, 26214400,
        array['image/png', 'image/jpeg', 'image/bmp', 'image/webp', 'image/tiff'])
on conflict (id) do nothing;

drop policy if exists "analysis images: read own" on storage.objects;
create policy "analysis images: read own" on storage.objects
  for select to authenticated
  using (bucket_id = 'analysis-images' and (storage.foldername(name))[1] = (select auth.uid())::text);
