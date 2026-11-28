begin;

set local search_path = app, public, extensions;
select plan(8);

select has_table('app', 'expenses', 'cash expense ledger exists');
select ok(
  (select c.relrowsecurity from pg_class c
   join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'app' and c.relname = 'expenses'),
  'expense ledger has row-level security enabled'
);
select ok(
  (select count(*) = 3 from pg_policies
   where schemaname = 'app' and tablename = 'expenses'
     and policyname in ('expenses_admin_select', 'expenses_admin_insert', 'expenses_admin_update')),
  'only explicit administrator policies are configured'
);
select throws_ok(
  $$insert into app.expenses (category, description, amount_minor, paid_at, idempotency_key)
    values ('unknown', 'invalid category', 100, now(), 'expense-invalid-category')$$,
  '23514', null, 'unknown expense categories are rejected'
);
select throws_ok(
  $$insert into app.expenses (category, description, amount_minor, paid_at, idempotency_key)
    values ('materials', 'invalid amount', 0, now(), 'expense-invalid-amount')$$,
  '23514', null, 'non-positive expense amounts are rejected'
);

insert into app.expenses (id, category, description, amount_minor, paid_at, idempotency_key)
values ('55000000-0000-4000-8000-000000000001', 'materials', 'Prueba', 1000,
        '2026-11-20 00:00:00+00', 'expense-append-only-test');

update app.expenses set status = 'voided'
where id = '55000000-0000-4000-8000-000000000001';
select is(
  (select status::text from app.expenses where id = '55000000-0000-4000-8000-000000000001'),
  'voided', 'a recorded expense can only be marked voided'
);
select throws_ok(
  $$update app.expenses set amount_minor = 1
    where id = '55000000-0000-4000-8000-000000000001'$$,
  'P0001', null, 'expense values cannot be edited in place'
);
select throws_ok(
  $$delete from app.expenses where id = '55000000-0000-4000-8000-000000000001'$$,
  '55000', null, 'expense records cannot be deleted'
);

select * from finish();
rollback;
