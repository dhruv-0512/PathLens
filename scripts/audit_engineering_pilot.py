"""Read-only independent aggregation of the first four engineering builds."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from math import ceil
import re

from scripts import stage_b_prepare as prep
from scripts.confirmatory_evidence import read, decode, require, match
from scripts.confirmatory_session import classify
from pathlens.lab.qualification import EGRESS
from pathlens.measured import calibrate


def counters(snapshot):
    m = re.search(r'Sent (\d+) bytes (\d+) pkt \(dropped (\d+),',snapshot['raw'])
    require(m, 'Unrecognized counter format')
    return tuple(map(int,m.groups()))


def audit(root):
    require(root.is_dir() and not root.is_symlink())
    fixture = root.parent/'engineering-pilot-fixture'
    expected = prep.engineering(fixture,None,4)
    # Only this immutable pre-migration pilot can retain the earlier source hashes.
    pilot = read(root/'pilot.json')
    if sha256((root/'pilot.json').read_bytes()).hexdigest() == (
            'e57a2079088c385e721ed2403581003ce938398d28ad23d12f30821a4a129c98'):
        for field in ('source_sha256', 'analysis_sha256'):
            expected[field] = pilot[field]
    match(pilot,expected,'Pilot schedule or version mismatch')
    ledger = read(fixture/'ledger.json')
    qualification = read(root/'qualification.json')
    details, residuals, lags, slack, closure, spacing = {}, [], [], [], [], []
    windows = sent = received = 0
    for build in expected['builds']:
        key = build['id']
        folder = root/key
        assignment = ledger[key]
        state = classify(folder,build,assignment)
        require(state=='complete', f'{key}: {state}')
        match(qualification['states'][key],state)
        trace = read(folder/'trace.json')
        labels = calibrate(*trace['pre'])
        match(labels,calibrate(*trace['post']))
        review = read(folder/'review.json')
        stats = read(folder/'queue-stats.json')
        target = assignment['condition']
        totals = Counter()
        for phase,record in review.items():
            windows += 1
            rows = [decode(line) for line in (folder/f'{phase}.sender.jsonl').read_text().splitlines()]
            receiver = read(folder/f'{phase}.receiver.json')
            ids = {event['id'] for event in receiver['events']}
            control = phase.startswith(('pre-','post-')) or phase in ('baseline','recovery')
            require(len(rows)==(128 if control else 8))
            require([r['id'] for r in rows]==list(range(len(rows))))
            require(len(ids)==len(receiver['events']) and ids <= set(range(len(rows))))
            totals['control' if control else 'diagnostic'] += len(rows)
            sent += len(rows)
            received += len(ids)
            totals['losses'] += len(rows)-len(ids)
            lag = [r['start_ns']-r['origin_ns']-r['offset_ms']*1000000 for r in rows]
            match(lag,record['lag_ns'])
            lags.extend(lag)
            spacing.extend(b['start_ns']-a['start_ns'] for a,b in zip(rows,rows[1:]))
            slack.append(receiver['deadline_ns']-rows[-1]['sent_ns'])
            closure.append(receiver['closed_ns']-receiver['deadline_ns'])
            branch = phase.split('-')[-1] if control else target
            if branch not in EGRESS:
                require(len(ids)==len(rows),'Unexpected clean loss')
                continue
            role,device = EGRESS[branch]
            snapshots = {s['stage']:counters(s) for s in stats if
                         (s['phase'],s['role'],s['device'])==(phase,role,device)}
            delta = [b-a for a,b in zip(snapshots['installed'],snapshots['end'])]
            exposed = [r for r in rows if branch in ('shared',labels[r['sport']])]
            delivered = [r for r in exposed if r['id'] in ids]
            missing = len(exposed)-len(delivered)
            predicted = [sum(r['size']+42 for r in delivered),len(delivered),missing]
            diff = [a-b for a,b in zip(delta,predicted)]
            match(diff,[record['residual_'+k] for k in ('bytes','packets','drops')])
            totals['unexposed_missing'] += len(rows)-len(ids)-missing
            if any(diff):
                residuals.append(dict(build=key,phase=phase,branch=branch,observed=delta,
                                      expected=predicted,residual=diff,exposed=len(exposed),
                                      could_include_missing=record['could_include_missing']))
        require(totals['control']==768 and totals['diagnostic']==320)
        diag = read(root/f'{key}-audit.json')
        match(diag,qualification['diagnostics'][key])
        match(sorted(diag['residual_windows']),sorted(r['phase'] for r in residuals if r['build']==key))
        predictions = read(folder/'result.json')['predictions']
        policies = {}
        for name,checkpoints in predictions.items():
            allocation = [Counter(labels[p] for p in batch['ports']) for batch in trace[name]]
            policies[name] = dict(upper_per_batch=[x['upper'] for x in allocation],
                v1=[checkpoints[str(b)]['bayes']['group_choice'] for b in (8,16,32,64)],
                v2=[checkpoints[str(b)]['bayes_v2'] for b in (8,16,32,64)])
        details[key] = dict(target=target, counts=totals, mapping=Counter(labels.values()),
                            policies=policies, elapsed=read(folder/'manifest.json')['elapsed_seconds'],
                            allocated_bytes=diag['allocated_bytes'])
    require(sent==4352 and windows==184)
    lags.sort()
    seconds = sum(x['elapsed'] for x in details.values())
    size = sum(x['allocated_bytes'] for x in details.values())
    return dict(builds=details, sent=sent,received=received,windows=windows,
                counter_order=['bytes','packets','drops'],residuals=residuals,
                residual_count=len(residuals),missed_slots=sum(x>=5000000 for x in lags),
                lag_ms={str(q):lags[ceil(q*sent)-1]/1e6 for q in (.5,.95,.99,1)},
                min_spacing_ms=min(spacing)/1e6,min_deadline_margin_ms=min(slack)/1e6,
                max_close_lag_ms=max(closure)/1e6,
                projections={n:dict(topology_hours=seconds*n/4/3600,bytes=size*n/4)
                             for n in (4,40,480)},
                sha256={str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest()
                        for p in root.rglob('*') if p.is_file() and not p.is_symlink()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('report',type=Path)
    args=parser.parse_args()
    require(not args.report.resolve().is_relative_to(args.directory.resolve()))
    data=audit(args.directory)
    with args.report.open('x') as stream:
        json.dump(data,stream,indent=2,allow_nan=False)
    print({k:v for k,v in data.items() if k not in ('builds','sha256','residuals')})
