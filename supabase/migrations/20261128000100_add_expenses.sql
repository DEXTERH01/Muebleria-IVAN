begin;

create table app.expenses (
  id uuid primary key default gen_random_uuid(),
  category text not null,
  description text not null,
  amount_minor bigint not null,
  currency char(3) not null default 'PEN',
  method app.payment_method,
  reference text,
  paid_at timestamptz not null,
  status app.payment_status not null default 'recorded',
  actor_user_id uuid references app.profiles(user_id) on delete set null,
  idempotency_key text not null unique,
  reverses_expense_id uuid unique references app.expenses(id) on delete restrict,
  created_at timestamptz not null default timezone('utc', now()),
  constraint expenses_category_valid check (
    category in ('materials', 'labor', 'rent_services', 'delivery', 'maintenance', 'other')
  ),
  constraint expenses_description_not_blank check (btrim(description) <> ''),
  constraint expenses_amount_positive check (amount_minor > 0),
  constraint expenses_currency_pen check (currency = 'PEN'),
  constraint expenses_reference_not_blank check (reference is null or btrim(reference) <> ''),
  constraint expenses_idempotency_key_not_blank check (btrim(idempotency_key) <> ''),
  constraint expenses_not_self_reversal check (
    reverses_expense_id is null or reverses_expense_id <> id
  )
);

create index expenses_paid_at_idx on app.expenses (paid_at desc, id);
create index expenses_category_paid_at_idx on app.expenses (category, paid_at desc)
  where status = 'recorded' and reverses_expense_id is null;

create function app.validate_expense_update() returns trigger
  language plpgsql
  set search_path = ''
as $$
begin
  if old.status <> 'recorded'
     or new.status <> 'voided'
     or (to_jsonb(new) - 'status') <> (to_jsonb(old) - 'status') then
    raise exception 'expenses are immutable; record a reversal instead';
  end if;
  return new;
end;
$$;

create trigger expenses_reversal_only
before update on app.expenses
for each row execute function app.validate_expense_update();

create trigger expenses_no_delete
before delete on app.expenses
for each row execute function app.reject_mutation();

alter table app.expenses enable row level security;

create policy expenses_admin_select on app.expenses for select to authenticated
  using ((select app.is_admin()));
create policy expenses_admin_insert on app.expenses for insert to authenticated
  with check ((select app.is_admin()));
create policy expenses_admin_update on app.expenses for update to authenticated
  using ((select app.is_admin())) with check ((select app.is_admin()));

grant select on app.expenses to authenticated;
grant insert, update on app.expenses to authenticated;
grant all on app.expenses to service_role;
revoke execute on function app.validate_expense_update() from public, anon, authenticated;
grant execute on function app.validate_expense_update() to service_role;

commit;
