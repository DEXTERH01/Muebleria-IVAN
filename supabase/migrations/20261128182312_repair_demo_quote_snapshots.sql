-- Repair only the three deterministic demo fixtures written before the API contract.
-- Retain their recorded components and totals; never reprice from today's catalog.
-- extrasMinor had no finer allocation, so it remains an unclassified rules adjustment.
with legacy as (
  select qi.*
  from app.quote_items qi
  where qi.id in (
    '61000000-0000-4000-8000-000000000001'::uuid,
    '61000000-0000-4000-8000-000000000002'::uuid,
    '61000000-0000-4000-8000-000000000003'::uuid
  )
    and qi.calculation_breakdown ? 'baseMinor'
    and not qi.calculation_breakdown ? 'pricing'
    and qi.quantity = 1
    and jsonb_array_length(qi.accessories) = 1
), repaired as (
  select l.id,
    (select jsonb_agg(jsonb_build_object(
      'id', a.id, 'code', a.code, 'name', a.name,
      'adjustmentMinor', coalesce((l.calculation_breakdown->>'accessoriesMinor')::bigint, 0),
      'quantity', option.value->'quantity'
    ) order by option.ordinality)
      from jsonb_array_elements(l.accessories) with ordinality as option(value, ordinality)
      join app.accessories a on a.code = option.value->>'code'
    ) as accessories,
    jsonb_build_object(
      'pricing', jsonb_build_object(
        'referenceBaseMinor', l.base_price_minor,
        'sizeAdjustedBaseMinor', l.base_price_minor + coalesce((l.calculation_breakdown->>'sizeMinor')::bigint, 0),
        'materialMinor', coalesce((l.calculation_breakdown->>'materialMinor')::bigint, 0),
        'finishMinor', coalesce((l.calculation_breakdown->>'finishMinor')::bigint, 0),
        'accessoriesMinor', coalesce((l.calculation_breakdown->>'accessoriesMinor')::bigint, 0),
        'rulesMinor', coalesce((l.calculation_breakdown->>'discountMinor')::bigint, 0)
          + coalesce((l.calculation_breakdown->>'extrasMinor')::bigint, 0),
        'unitTotalMinor', l.line_total_minor / l.quantity
      ),
      'material', jsonb_build_object(
        'id', m.id, 'code', m.code, 'name', m.name,
        'adjustmentMinor', coalesce((l.calculation_breakdown->>'materialMinor')::bigint, 0)
      ),
      'finish', jsonb_build_object(
        'id', f.id, 'code', f.code, 'name', f.name,
        'adjustmentMinor', coalesce((l.calculation_breakdown->>'finishMinor')::bigint, 0)
      ),
      'appliedRules', '[]'::jsonb,
      'legacySeedSnapshot', jsonb_build_object(
        'pricing', l.calculation_breakdown, 'accessories', l.accessories
      )
    ) as calculation_breakdown
  from legacy l
  join app.materials m on m.id = l.material_id
  join app.finishes f on f.id = l.finish_id
)
update app.quote_items qi
set accessories = r.accessories, calculation_breakdown = r.calculation_breakdown
from repaired r
where qi.id = r.id;
