"""Convert deterministic CSV histories without adding synchronization to training."""
import csv
from torch.utils.tensorboard import SummaryWriter
from .experiment import ART
for mode in ('residual','direct'):
    path=ART/f'{mode}_loss.csv'
    if not path.exists():continue
    writer=SummaryWriter(str(ART/'tensorboard'/mode))
    with path.open() as f:
        for r in csv.DictReader(f):
            for k in ('supervised','optical','sers','validation'):
                if r[k]!='':writer.add_scalar('loss/'+k,float(r[k]),int(r['step']))
    writer.close()
