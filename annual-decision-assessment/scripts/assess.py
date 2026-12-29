"""Deterministic annual assessment JSON analysis; does not author spreadsheets."""
import argparse
import datetime as dt
import json
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


def week_number(value):
    n = int(value)
    if isinstance(value, bool) or not 1 <= n <= 53 or float(value) != n:
        raise ValueError('invalid week number: '+str(value))
    return n


def score(config, data):
    year = int(config['year'])
    cutoff = dt.date.fromisoformat(config['cutoff'])
    if cutoff.year != year:
        raise ValueError('cutoff must belong to assessment year')
    units = {u['code']: u for u in config['units']}
    if len(units) != len(config['units']):
        raise ValueError('duplicate unit codes')
    weights = config.get('meeting_weights', [0.2, 0.8])
    if len(weights) != 2 or min(weights) < 0 or abs(sum(weights)-1) > 1e-10:
        raise ValueError('invalid meeting weights')
    scope = {}
    for code, unit in units.items():
        if unit['type'] not in ('administrative', 'teaching'):
            raise ValueError('invalid unit type: '+code)
        scope[code] = {(p['term'], week_number(w)) for p in unit.get('periods', config['periods']) for w in p['weeks']}
        if not scope[code]:
            raise ValueError('empty applicable week set: '+code)
    issues, audit = [], []
    overrides = config.get('overrides', {})
    completed = set()
    for x in overrides.get('completed', []):
        if not x.get('reason'):
            raise ValueError('completion override requires reason')
        completed.add((str(x['id']), x['unit_code']))
    records, included_pairs = {}, set()
    count, done = defaultdict(int), defaultdict(int)
    for item in data.get('meetings', []):
        if isinstance(item['id'], float):
            raise ValueError('task ID must not be floating point')
        tid = str(item['id'])
        signature = {k: item.get(k) for k in ['assigned_at','due_at','responsibility_codes','percent','status']}
        if tid in records:
            if records[tid] != signature:
                raise ValueError('conflicting task ID: '+tid)
            audit.append({'kind':'meeting','id':tid,'decision':'duplicate'})
            continue
        records[tid] = signature
        try:
            assigned = dt.date.fromisoformat(str(item['assigned_at'])[:10])
            due = dt.date.fromisoformat(str(item['due_at'])[:10])
        except (ValueError, KeyError, TypeError):
            issues.append('missing/invalid meeting date: '+tid)
            continue
        if assigned.year != year or due > cutoff:
            audit.append({'kind':'meeting','id':tid,'decision':'outside date scope'})
            continue
        codes = set(item.get('responsibility_codes', []))
        if not codes:
            issues.append('no mapped responsibility: '+tid)
        for code in codes:
            if code not in units:
                issues.append('unknown meeting unit: '+tid+'/'+code)
                continue
            if units[code]['type'] == 'teaching':
                audit.append({'kind':'responsibility','id':tid,'unit':code,'decision':'teaching ignored'})
                continue
            pair = tid, code
            included_pairs.add(pair)
            count[code] += 1
            try:
                percent = float(item.get('percent') or 0)
                if not 0 <= percent <= 100:
                    raise ValueError('invalid percentage')
                is_complete = percent == 100 and item.get('status') in ('进行中','已办结')
            except (ValueError, TypeError):
                is_complete = False
                issues.append('invalid completion percentage: '+tid+'/'+code)
            done[code] += int(is_complete or pair in completed)
            audit.append({'kind':'responsibility','id':tid,'unit':code,'decision':'included'})
    for pair in completed - included_pairs:
        issues.append('completion override not in eligible responsibilities: '+str(pair))
    reports = {}
    for item in data.get('reports', []):
        if isinstance(item['id'], float):
            raise ValueError('report ID must not be floating point')
        rid = str(item['id'])
        signature = {k:item.get(k) for k in ['unit_code','term','start_week','end_week']}
        try:
            start = week_number(item['start_week'])
            end = week_number(item['end_week'])
            if start > end:
                raise ValueError('reversed week range')
            signature.update(start_week=start, end_week=end)
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ValueError('invalid report week range: '+rid)
        if rid in reports and reports[rid] != signature:
            raise ValueError('conflicting report ID: '+rid)
        reports[rid] = signature
        if item['unit_code'] not in units:
            issues.append('unknown report unit: '+item['unit_code'])
    submitted = defaultdict(set)
    for item in data.get('details', []):
        rid = str(item['report_id'])
        if rid not in reports:
            issues.append('detail without report: '+rid)
            continue
        parent = reports[rid]
        code = parent['unit_code']
        if code not in units:
            continue
        if not str(item.get('plan') or '').strip() and not str(item.get('summary') or '').strip():
            continue
        for week in range(int(parent['start_week']), int(parent['end_week'])+1):
            key = parent['term'], week
            if key in scope[code]:
                submitted[code].add(key)
    for x in overrides.get('submitted', []):
        code, key = x['unit_code'], (x['term'], week_number(x['week']))
        if not x.get('reason'):
            raise ValueError('submission override requires reason')
        if code not in scope or key not in scope[code]:
            issues.append('submission override outside applicable weeks: '+str(x))
        else:
            submitted[code].add(key)
    peers = [c for c in units if count[c] > 0]
    mean_n = sum(count[c] for c in peers)/len(peers) if peers else None
    mean_r = sum(done[c]/count[c] for c in peers)/len(peers) if peers else None
    def grade(x, a, b, c):
        return 1 if x >= c else .8 if x >= b else .6 if x >= a else .4
    scores, grades = {}, {}
    for c in peers:
        q = grade(count[c], mean_n*.5, mean_n, mean_n*1.5)
        f = grade(done[c]/count[c], mean_r*.5, mean_r, (1+mean_r)/2)
        grades[c] = q, f
        scores[c] = 2*(weights[0]*q+weights[1]*f) if done[c] else 0
    mean_score = sum(scores.values())/len(peers) if peers else None
    output = []
    for c, u in units.items():
        weekly = len(submitted[c])/len(scope[c])
        meeting = 0 if u['type']=='teaching' else scores.get(c, mean_score)
        total = float(Decimal(str(weekly+meeting)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)) if meeting is not None else None
        if meeting is None:
            issues.append('no peer meeting mean for no-task unit: '+c)
        output.append({'code':c,'name':u['name'],'type':u['type'],'tasks':count[c],
                       'completed':done[c],'completion_rate':done[c]/count[c] if count[c] else None,
                       'quantity_grade':grades.get(c,(None,None))[0], 'rate_grade':grades.get(c,(None,None))[1],
                       'submitted_weeks':len(submitted[c]),'applicable_weeks':len(scope[c]),
                       'weekly_score':weekly,'meeting_score':meeting,'total':total})
    return {'unit_results':output,'averages':{'task_count':mean_n,'unit_completion_rate':mean_r,'meeting_score':mean_score},
            'issues':sorted(set(issues)),'provisional':bool(issues),'scope_audit':audit}


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    for key in ('config','input','output'):
        p.add_argument('--'+key,required=True)
    args=p.parse_args()
    result=score(json.loads(Path(args.config).read_text(encoding='utf-8-sig')),
                 json.loads(Path(args.input).read_text(encoding='utf-8-sig')))
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'units':len(result['unit_results']),'provisional':result['provisional'],'issues':len(result['issues'])},ensure_ascii=False))
