"""Optional validation-only experiments, isolated from the approved run."""
import argparse,os,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--enable',action='store_true');p.add_argument('--trials',type=int,default=5);args=p.parse_args()
if not args.enable:raise SystemExit('OFF: pass --enable to create separate validation-only experiments. Never use test scores as objectives.')
import optuna
root=Path(__file__).resolve().parent

def objective(trial):
    run=root/'sweeps'/str(trial.number);run.mkdir(parents=True,exist_ok=True)
    lr=trial.suggest_float('learning_rate',1e-4,1e-3,log=True)
    conf=(root/'config.toml').read_text().replace('learning_rate = 0.0003',f'learning_rate = {lr}')
    config=run/'config.toml';config.write_text(conf)
    subprocess.run([sys.executable,'-m','immunotrace.train','--config',str(config)],cwd=root,env={**os.environ,'IMT_RUN_DIR':str(run)},check=True)
    import json
    return sum(json.loads((run/f'{mode}_run.json').read_text())['best_validation_loss'] for mode in ('residual','direct'))/2
study=optuna.create_study(direction='minimize',sampler=optuna.samplers.TPESampler(seed=20261125));study.optimize(objective,n_trials=args.trials)
