"""Stage B preparation and explicit engineering pilot. Preview by default."""
import argparse
import json
import os
import secrets
from hashlib import sha256
from pathlib import Path
from . import confirmatory_dry_run as dry
from . import confirmatory_session as session
from .confirmatory_statistics import simulate


def prepare(root):
    root.mkdir(mode=0o700)
    seeds = {stream: secrets.randbits(128) for stream in dry.STREAMS}
    builds, ledger = dry.schedule(seeds)
    dry.validate(builds, ledger, seeds)
    # Candidate material is deliberately not accepted as a frozen measured plan.
    dry.write(root/'study-seeds.json', seeds)
    dry.write(root/'plan.json', dict(dry.metadata(seeds, measured=True), builds=builds))
    dry.write(root/'ledger.json', ledger)
    dry.write(root/'candidate.json', dict(status='awaiting-independent-approval',
        commitments=dry.commitments(seeds),
        plan_sha256=sha256((root/'plan.json').read_bytes()).hexdigest(),
        ledger_sha256=sha256((root/'ledger.json').read_bytes()).hexdigest(),
        **session.version_hashes()))
    (root/'registry').mkdir(mode=0o700)
    # Separate pilot seed domain and directory, never pooled into confirmation.
    pilot_seeds = {stream: secrets.randbits(128) for stream in dry.STREAMS}
    dry.generate(root/'engineering-pilot-fixture', pilot_seeds)
    dry.write(root/'pilot-protocol.json', dict(status='proposal',
        initial_builds=4, conditions=['healthy','upper','lower','shared'],
        escalation='one separate 40-build engineering session after four-build qualification',
        outcomes='infrastructure only; excluded from confirmation',
        required=['timing','queue-accounting','mapping-stability','cleanup','signal-recovery']))
    return {'directory': str(root), 'status': 'candidate-only', 'builds':len(builds)}


def power(trials):
    return dict(synthetic=True, limitation='Sign-flip component only, not power of the joint CI decision; no adequacy claim',
        scenarios=[simulate(trials=trials, seed=783401+i, discordance=.4,
            effect=effect, correlation=rho, drop=drop, win_drop=drop,
            minimum_sessions=12, alpha=.05)
            for i,(effect,rho,drop) in enumerate((e,r,d) for e in (0,.1)
                for r in (0,.05,.2) for d in (0,.001,.005))],
        all_480_completion={str(p):(1-p)**480 for p in (0,.001,.005,.01)})


def inspect(root, block):
    seeds=dry.read(root/'study-seeds.json')
    builds=dry.checked_plan((root/'plan.json').read_bytes(),seeds,measured=True)
    ledger=dry.read(root/'ledger.json'); dry.validate(builds,ledger,seeds)
    header=dry.read(block/'session.json')
    expected=session.summary(builds,header['session'],header['freeze'])
    if header != dict(expected,kernel=header['kernel']):
        raise ValueError('Session header mismatch')
    states=session.reconcile(block,expected,ledger)
    sequence = list(states.values())
    return dict(states=states, continuation_candidate=(
        'unstarted' in sequence and set(sequence) <= {'complete','unstarted'}
        and sequence == sorted(sequence) and not (block/'complete.json').exists()),
        warning='Read-only classification; independent claim/freeze adjudication still required')


def engineering(plan, output, count, execute=False):
    builds, seeds, digest = dry.fixture_plan(plan)
    ledger = dry.read(plan/'ledger.json'); dry.validate(builds,ledger,seeds)
    if plan.name != 'engineering-pilot-fixture':
        raise ValueError('Engineering fixture required')
    selected = builds[40:80] if count == 40 else [next(b for b in builds[:40]
        if ledger[b['id']]['condition'] == condition)
        for condition in ('healthy','upper','lower','shared')]
    preview = dict(engineering_only=True, excluded_from_confirmation=True,
        builds=selected, plan_sha256=digest, **session.version_hashes())
    if not execute: return preview
    import platform
    from pathlens.lab.timing import budget, BUILD_SECONDS
    from .confirmatory_lab import attempt
    if platform.system() != 'Linux' or os.geteuid() != 0:
        raise ValueError('Engineering collection requires root in dedicated Linux VM')
    if output is None or output.parent.resolve() != plan.parent.resolve() or not output.name.startswith('engineering-pilot-run-'):
        raise ValueError('Use a fresh engineering-pilot-run-* sibling directory')
    output.mkdir(mode=0o700)
    dry.write(output/'pilot.json',preview)
    states, diagnostics = {}, {}
    for build in selected:
        if session.version_hashes() != {k:preview[k] for k in ('source_sha256','analysis_sha256')}:
            raise ValueError('Source changed during engineering pilot')
        with budget(BUILD_SECONDS):
            attempt(output/build['id'],build,ledger[build['id']])
        state=session.classify(output/build['id'],build,ledger[build['id']])
        states[build['id']]=state
        if state != 'complete': raise ValueError('Stop: engineering evidence or cleanup unresolved')
        folder = output/build['id']
        review = dry.read(folder/'review.json')
        diagnostics[build['id']] = dict(
            windows=len(review), stable_mapping=True, cleanup_verified=True,
            elapsed_seconds=dry.read(folder/'manifest.json')['elapsed_seconds'],
            allocated_bytes=sum(p.stat().st_blocks*512 for p in folder.iterdir()),
            missed_slots=sum(r['missed_slots'] for r in review.values()),
            maximum_lag_ns=max(max(r['lag_ns']) for r in review.values()),
            residual_windows=[name for name,r in review.items() if any(
                r.get('residual_'+key,0) for key in ('bytes','packets','drops'))],
            healthy_losses=sum(r['endpoint_losses'] for r in review.values()
                               if 'exposed' not in r))
        dry.write(output/(build['id']+'-audit.json'),diagnostics[build['id']])
    report=dict(states=states, diagnostics=diagnostics, replay_and_integrity_passed=True,
        qualification='INCONCLUSIVE: operator must review timing/queue residuals and interruption exercises')
    dry.write(output/'qualification.json',report)
    return report


def freeze_candidate(root, choices, output):
    """Materialize an external freeze only for explicitly supplied choices."""
    from .confirmatory_statistics import validate_choices
    from .confirmatory_evidence import match, require, read_bytes
    statistics = dry.read(choices)
    validate_choices(statistics)
    require(not output.resolve().is_relative_to(root.resolve()), 'Use independent storage')
    seeds = dry.read(root/'study-seeds.json')
    raw = read_bytes(root/'plan.json')
    builds = dry.checked_plan(raw, seeds, measured=True)
    dry.validate(builds, dry.read(root/'ledger.json'), seeds)
    require(session.PUBLIC.isdisjoint(seeds.values()), 'Public fixture seed')
    fields = dict(commitments=dry.commitments(seeds), plan_sha256=sha256(raw).hexdigest(),
                  ledger_sha256=sha256(read_bytes(root/'ledger.json')).hexdigest(),
                  **session.version_hashes())
    match(dry.read(root/'candidate.json'), dict(status='awaiting-independent-approval', **fields),
          'Candidate changed since commitment')
    dry.write(output, dict(schema='stage-b-v2', statistics=statistics, **fields))
    return dict(path=str(output), sha256=sha256(read_bytes(output)).hexdigest())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare'); p.add_argument('directory',type=Path)
    p=sub.add_parser('power'); p.add_argument('--trials',type=int,default=1000)
    p=sub.add_parser('inspect'); p.add_argument('plan',type=Path); p.add_argument('block',type=Path)
    p=sub.add_parser('pilot'); p.add_argument('plan',type=Path)
    p.add_argument('--output',type=Path); p.add_argument('--builds',type=int,choices=(4,40),default=4)
    p.add_argument('--execute-engineering-pilot',action='store_true')
    sub.add_parser('hashes')
    p=sub.add_parser('freeze')
    for name in ('plan','choices','output'):
        p.add_argument(name,type=Path)
    a=parser.parse_args()
    if a.command=='prepare': result=prepare(a.directory)
    elif a.command=='power': result=power(a.trials)
    elif a.command=='inspect': result=inspect(a.plan,a.block)
    elif a.command=='freeze': result=freeze_candidate(a.plan,a.choices,a.output)
    elif a.command=='pilot': result=engineering(a.plan,a.output,a.builds,a.execute_engineering_pilot)
    else: result=session.version_hashes()
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__': main()
