create table if not exists public.users (
  id uuid primary key,
  display_name text not null default 'CAD Engineer',
  email text,
  photo_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.projects (
  id text primary key,
  owner_id uuid not null references public.users(id) on delete cascade,
  name text not null,
  active_file_name text not null default 'main.kcl',
  unit text not null default 'mm' check (unit in ('mm', 'cm', 'in')),
  kcl_code text not null default '',
  freecad_macro_code text not null default '',
  parameters jsonb not null default '[]'::jsonb,
  features jsonb not null default '[]'::jsonb,
  parts jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.project_messages (
  id text primary key,
  project_id text not null references public.projects(id) on delete cascade,
  owner_id uuid not null references public.users(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  text text not null,
  mode text not null check (mode in ('Auto', 'Precise', 'Concept')),
  summary text not null default '',
  created_at timestamptz not null default now()
);

alter table public.users enable row level security;
alter table public.projects enable row level security;
alter table public.project_messages enable row level security;

create policy "Users manage their profile" on public.users
  for all using (auth.uid() = id) with check (auth.uid() = id);

create policy "Users manage their projects" on public.projects
  for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);

create policy "Users manage their project messages" on public.project_messages
  for all using (auth.uid() = owner_id) with check (auth.uid() = owner_id);
