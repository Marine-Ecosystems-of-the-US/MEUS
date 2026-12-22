#!/usr/bin/env python3
"""Validate MEUS v1.0.0 products. Install: pip install jsonschema
Usage: python validate_meus_json.py product.json (or a delivery folder)
       python validate_meus_json.py --self-test
"""
import argparse
import calendar
import json
import math
import sys
from copy import deepcopy
from datetime import date, timedelta
from itertools import islice
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).with_name('MEUS_JSON_Schema.json')


def load_json(path):
    """Strict JSON: no duplicate keys, NaN, or Infinity."""
    def reject_constant(value):
        raise ValueError(f'Nonstandard JSON constant: {value}')

    def unique_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f'Duplicate JSON key: {key}')
            obj[key] = value
        return obj

    with Path(path).open(encoding='utf-8') as f:
        return json.load(f, parse_constant=reject_constant, object_pairs_hook=unique_pairs)


def all_finite(obj):
    if isinstance(obj, float):
        return math.isfinite(obj)
    if isinstance(obj, dict):
        return all(all_finite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return all(all_finite(v) for v in obj)
    return True


def matches_type(value, kind):
    if value is None:
        return True
    if kind == 'number':
        return type(value) in (int, float)
    if kind == 'integer':
        return type(value) is int or (type(value) is float and value.is_integer())
    if kind == 'string':
        return type(value) is str
    return type(value) is bool


def category_key(value):
    # Treat 1 and 1.0 as the same JSON number, but do not confuse true with 1.
    return ('number' if type(value) in (int, float) else type(value).__name__, value)


def infer_end(start, cadence, window_end):
    if cadence == 'weekly':
        return start + timedelta(days=6)
    if cadence == 'monthly':
        return date(start.year, start.month, calendar.monthrange(start.year, start.month)[1])
    if cadence == 'annual':
        return date(start.year, 12, 31)
    if cadence == 'period':
        return window_end
    return start


def validate_product(obj, schema=None):
    """Return a list of errors; an empty list is valid. Also usable in notebooks."""
    schema = load_json(SCHEMA_PATH) if schema is None else schema
    if not all_finite(obj):
        return ['Non-finite numeric value; use null for missing data.']
    checker = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [f'{e.json_path}: {e.message}' for e in islice(checker.iter_errors(obj), 20)]
    if errors:
        return errors

    def require(ok, message):
        if not ok:
            errors.append(message)

    ps, pe = (date.fromisoformat(obj['period'][key]) for key in ('start', 'end'))
    require(ps <= pe, 'period.start must not follow period.end')
    coverage = obj.get('metadata', {}).get('coverage')
    if coverage is not None:
        cs, ce = (date.fromisoformat(coverage[key]) for key in ('start', 'end'))
        require(ps <= cs <= ce <= pe, 'metadata.coverage must lie inside period')
    variables = obj['variables']
    primary = obj['primary_variable']
    require(primary in variables, 'primary_variable must be declared in variables')
    require(not {'date', 'period_end'}.intersection(variables), 'date and period_end are reserved variable names')
    categories = {}
    for name, spec in variables.items():
        kind = spec.get('data_type', 'number')
        if 'categories' in spec:
            values = [c['value'] for c in spec['categories']]
            require(all(matches_type(v, kind) for v in values), f'{name}: category values must match data_type')
            keys = {category_key(v) for v in values}
            require(len(keys) == len(values), f'{name}: duplicate category codes')
            categories[name] = keys

    def check_values(name, values):
        kind = variables[name].get('data_type', 'number')
        for value in values:
            if not matches_type(value, kind):
                errors.append(f'{name}: {value!r} is not {kind} or null')
                break
            if value is not None and name in categories and category_key(value) not in categories[name]:
                errors.append(f'{name}: undeclared category code {value!r}')
                break

    data = obj['data']
    if obj['product_type'] == 'map':
        lat, lon = data['latitude'], data['longitude']
        require(all(-90 <= x <= 90 for x in lat), 'latitude outside [-90, 90]')
        lo, hi = (-180, 180) if data['longitude_convention'] == '-180_to_180' else (0, 360)
        require(all(lo <= x < hi for x in lon), 'longitude outside declared convention')
        for axis, label in ((lat, 'latitude'), (lon, 'longitude')):
            if len(axis) > 1:
                step = axis[1] - axis[0]
                require(step > 0 and all(b > a and math.isclose(b-a, step, rel_tol=1e-7, abs_tol=1e-7)
                                        for a, b in zip(axis, axis[1:])),
                        f'{label} must be strictly increasing and regularly spaced')
        values = data['values']
        require(set(values) == set(variables), 'Map values must match declared variables exactly')
        for name in set(values) & set(variables):
            grid = values[name]
            require(len(grid) == len(lat) and all(len(row) == len(lon) for row in grid),
                    f'{name}: array shape must equal [latitude][longitude]')
            check_values(name, (v for row in grid for v in row))
    else:
        cadence = obj['temporal_resolution']
        if cadence == 'period':
            require(len(data) <= 1, 'period resolution allows at most one record')
        previous_end = None
        for i, record in enumerate(data):
            prefix = f'data[{i}]'
            require(set(record) - {'date', 'period_end'} == set(variables),
                    f'{prefix}: record must contain all declared variables and no undeclared values')
            start = date.fromisoformat(record['date'])
            try:
                expected_end = infer_end(start, cadence, pe)
            except OverflowError:
                errors.append(f'{prefix}: interval overflows supported calendar')
                continue
            end = date.fromisoformat(record['period_end']) if 'period_end' in record else expected_end
            if cadence == 'monthly':
                require(start.day == 1, f'{prefix}: monthly date must be first of month')
            if cadence == 'annual':
                require((start.month, start.day) == (1, 1), f'{prefix}: annual date must be January 1')
            if cadence == 'seasonal':
                require('period_end' in record, f'{prefix}: seasonal records require period_end')
            if cadence == 'period':
                require(start == ps, f'{prefix}: period record must start at period.start')
            if cadence not in ('seasonal', 'irregular'):
                require(end == expected_end, f'{prefix}: period_end does not match {cadence} interval')
            require(ps <= start <= end <= pe, f'{prefix}: interval must lie inside period')
            require(previous_end is None or start > previous_end, f'{prefix}: records must be sorted and non-overlapping')
            if coverage is not None and record.get(primary) is not None:
                require(cs <= start <= end <= ce, f'{prefix}: primary value outside metadata.coverage')
            previous_end = end
            if len(errors) >= 20:
                break
        for name in variables:
            check_values(name, (r.get(name) for r in data))
    return errors[:20]


def identity(obj):
    return (obj['schema_version'], obj['indicator'], obj['region'], obj['product_type'],
            obj.get('variant', 'default'), obj['period']['start'], obj['period']['end'])


def self_test(schema):
    valid = deepcopy(schema['examples'])
    # Additional positive tests: multi-year annual data, single-period summary,
    # irregular dates and missing observations, and singleton map axes.
    annual = deepcopy(valid[0]); annual.update(temporal_resolution='annual', period={'start':'2020-01-01','end':'2026-12-31'}, data=[{'date':'2020-01-01','ph':0},{'date':'2026-01-01','ph':8}]); valid.append(annual)
    single = deepcopy(valid[2]); single.update(temporal_resolution='period', data=[{'date':'2026-01-01','anomaly_km2':-100,'category_score':-1}]); valid.append(single)
    irregular = deepcopy(valid[0]); irregular.update(temporal_resolution='irregular', data=[{'date':'2026-01-03','ph':8.1},{'date':'2026-04-07','period_end':'2026-04-10','ph':None}]); valid.append(irregular)
    empty = deepcopy(valid[0]); empty['data'] = []; valid.append(empty)
    grid = deepcopy(valid[1]); grid['data'] = {'latitude':[70], 'longitude':[179.875,180.125], 'longitude_convention':'0_to_360', 'values':{'trend':[[0,None]]}}; valid.append(grid)
    coverage = deepcopy(valid[0]); coverage['metadata'] = {'coverage':{'start':'2026-01-01','end':'2026-02-28'}}; valid.append(coverage)
    for i, example in enumerate(valid):
        errors = validate_product(example, schema)
        assert not errors, (f'Valid example {i+1} rejected', errors)

    bad = []
    def case(i, modify):
        obj = deepcopy(valid[i]); modify(obj); bad.append(obj)
    case(0, lambda x: x.pop('source'))
    case(0, lambda x: x.update(unexpected=1))
    case(0, lambda x: x.update(schema_version='2.0.0'))
    case(0, lambda x: x.update(primary_variable='missing'))
    case(0, lambda x: x['data'][0].update(ph='8.06'))
    case(0, lambda x: x['data'][0].update(ph=True))
    case(0, lambda x: x['data'][0].update(undeclared=1))
    case(0, lambda x: x['data'][0].pop('ph'))
    case(0, lambda x: x['data'][0].update(date='2026-02-30'))
    case(0, lambda x: x['data'][0].update(date='2026-01-02'))
    case(0, lambda x: x['data'][0].update(period_end='2026-01-30'))
    case(0, lambda x: x['data'].append(deepcopy(x['data'][0])))
    case(0, lambda x: x['data'][0].update(ph=float('nan')))
    case(0, lambda x: x['period'].update(end='2025-01-01'))
    case(0, lambda x: x.update(metadata={'coverage':{'start':'2026-01-01','end':'2026-01-31'}}))
    case(1, lambda x: x['data']['values']['trend'].pop())
    case(1, lambda x: x['data'].update(latitude=[31,30]))
    case(1, lambda x: x['data'].update(longitude=[180,181]))
    case(1, lambda x: x['data'].update(longitude=[-120,-120.25]))
    case(1, lambda x: x['data']['values'].update(other=[[0,0],[0,0]]))
    case(1, lambda x: x.update(temporal_resolution='daily'))
    case(2, lambda x: x['data'][0].update(category_score=3))
    case(2, lambda x: x['variables']['category_score']['categories'].append({'value':1.0,'label':'Duplicate'}))
    case(2, lambda x: x['data'][0].update(category_score=0.5))
    case(4, lambda x: x['data'].append(deepcopy(x['data'][0])))
    case(5, lambda x: x.update(temporal_resolution='seasonal'))
    for i, example in enumerate(bad):
        assert validate_product(example, schema), f'Invalid example {i+1} accepted'
    print(f'Self-test passed: {len(valid)} valid and {len(bad)} invalid synthetic products.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='*', type=Path)
    parser.add_argument('--schema', type=Path, default=SCHEMA_PATH)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    schema = load_json(args.schema)
    Draft202012Validator.check_schema(schema)
    if args.self_test:
        self_test(schema)
    if not args.paths:
        if not args.self_test:
            parser.error('Provide a JSON product, delivery directory, or --self-test')
        return 0
    files = sorted({p.resolve() for path in args.paths for p in (path.rglob('*.json') if path.is_dir() else [path])})
    if not files:
        print('No JSON products found', file=sys.stderr)
        return 1
    seen = set(); failures = 0
    for path in files:
        try:
            obj = load_json(path)
            errors = validate_product(obj, schema)
            if not errors:
                key = identity(obj)
                if key in seen:
                    errors = ['Duplicate logical product identity']
                seen.add(key)
        except (OSError, ValueError, TypeError, OverflowError) as exc:
            errors = [str(exc)]
        if errors:
            failures += 1
            print(f'FAIL {path}')
            for error in errors:
                print(f'  {error}')
        else:
            print(f'PASS {path}')
    print(f'{len(files)-failures}/{len(files)} product files passed.')
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
