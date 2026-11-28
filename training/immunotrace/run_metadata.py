import csv,json,hashlib
from .experiment import ART,ROOT,SEEDS
for mode in ('residual','direct'):
    p=ART/f'{mode}_run.json'
    if not p.exists():raise RuntimeError(f'{mode} training did not finish')
    r=json.loads(p.read_text());rows=list(csv.DictReader((ART/f'{mode}_loss.csv').open()))
    elapsed=0.;previous=0.
    for row in rows:
        t=float(row['elapsed_seconds']);elapsed+=max(0.,t-previous) if t>=previous else t;previous=t
    r.update(accepted_history_elapsed_seconds=elapsed,seed=20261125,rust_seed_formula=f'{SEEDS["train"]} + 100000 + zero_based_step',split_manifest_sha256=hashlib.sha256((ART/'splits.json').read_bytes()).hexdigest(),deterministic_algorithms=True,physics_rows_per_batch=8,batch_size=128,loss_weights=[1.,.1,.1],replay_scope='pinned software + same device',model_source_sha256=hashlib.sha256((ROOT/'training/immunotrace/model.py').read_bytes()).hexdigest())
    p.write_text(json.dumps(r,indent=2))
