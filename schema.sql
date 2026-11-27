-- Выполнить в Supabase: SQL Editor -> New query -> Run

create table if not exists drivers (
  tg_id bigint primary key,
  name text not null,
  phone text not null,
  plate text not null,
  created_at timestamptz not null default now()
);

create table if not exists requests (
  id bigint generated always as identity primary key,
  driver_tg_id bigint not null references drivers (tg_id),
  source_message_id bigint not null,
  description text not null,
  category text not null,
  urgency text not null,
  location text not null,
  cargo text not null,
  photo_urls jsonb not null default '[]'::jsonb,
  status text not null default 'new' check (status in ('new', 'accepted', 'dispatched')),
  dispatcher_message_id bigint,
  created_at timestamptz not null default now(),
  -- дедупликация: повторная доставка того же сообщения не создаёт вторую заявку
  unique (driver_tg_id, source_message_id)
);

-- доступ для сервисного ключа через Data API (на случай, если
-- «Grant API access to new tables automatically» выключен в проекте)
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
