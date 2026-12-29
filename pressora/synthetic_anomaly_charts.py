"""Render the recorded experiment as standalone accessible SVG charts."""
import json
from xml.sax.saxutils import escape

import numpy as np
from sklearn.metrics import precision_recall_curve, roc_curve

COLORS = ("#006965", "#b94018", "#4542aa", "#955183")


def render(root):
    def load(key):
        return json.loads((root/(key+".json")).read_bytes())

    folder = root/"charts"
    folder.mkdir(exist_ok=True)
    h = load("heldout_evaluation")
    dev = load("hyperparameter_results")
    perf = load("performance")["runs"]
    names = ("original", "candidate")

    def write(key, title, body):
        (folder/(key+".svg")).write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 560" role="img">'
            f'<title>{escape(title)}</title><rect width="1040" height="560" fill="#f6fafc"/>'
            '<g font-family="Arial,sans-serif" font-size="16" fill="#16354b">'
            f'<text x="36" y="44" font-weight="bold" font-size="25">{escape(title)}</text>'
            +body+'</g></svg>',encoding="utf8")

    def plot(key, title, x, series, axis, ticks=None, top=1, bars=False):
        parts = []
        left, right = min(x), max(x)

        def X(i):
            return 104+864*(i-left)/(right-left)

        def Y(v):
            return 470-330*v/top

        for v in np.linspace(0,top,6):
            parts.append(f'<path d="M80 {Y(v)}H996" stroke="#cadce5"/>'
                         f'<text x="70" y="{Y(v)+5}" text-anchor="end">{v:.3g}</text>')
        for i, label in (ticks or [(v,f"{v:.2g}") for v in np.linspace(left,right,6)]):
            parts.append(f'<text x="{X(i)}" y="497" text-anchor="middle">{label}</text>')
        for j,(label,vals) in enumerate(series.items()):
            color = COLORS[j]
            parts.append(f'<text fill="{color}" x="{40+245*j}" y="97" font-weight="bold">{label}</text>')
            if bars:
                for i,v in zip(x,vals):
                    parts.append(f'<rect x="{X(i)-24+j*24}" y="{Y(v)}" width="22" height="{470-Y(v)}" fill="{color}"><title>{v:.4f}</title></rect>')
            else:
                pts = " ".join(f"{X(i):.2f},{Y(v):.2f}" for i,v in zip(x,vals))
                parts.append(f'<polyline points="{pts}" stroke="{color}" stroke-width="2.6" fill="none"/>')
                if len(x)<100:
                    for i,v in zip(x,vals):
                        parts.append(f'<circle cx="{X(i)}" cy="{Y(v)}" r="4" fill="{color}"><title>{v:.4f}</title></circle>')
        write(key,title,"".join(parts)+f'<text x="520" y="539" text-anchor="middle">{axis}</text>')

    def categories(key,title,labels,series,axis,top=1):
        plot(key,title,list(range(len(labels))),series,axis,list(enumerate(labels)),top,True)

    for name, m in [("phase12",load("baseline")["metrics"])]+[(k,h[k]["metrics"]) for k in names]:
        body = '<text x="385" y="119">Unflagged</text><text x="690" y="119">Flagged</text>'
        for j, label in enumerate(("Unshifted","Shifted")):
            body += f'<text x="110" y="{225+165*j}">{label}</text>'
        for i,k in enumerate(("tn","fp","fn","tp")):
            color = COLORS[int(i in (1,2))]
            x,y = 270+300*(i%2), 142+165*(i//2)
            body += (f'<rect x="{x}" y="{y}" width="292" height="157" rx="10" fill="{color}"/>'
                     f'<text x="{x+146}" y="{y+90}" fill="white" font-size="32" text-anchor="middle">{k.upper()} {m[k]:,}</text>')
        write(name,name.title()+" | Synthetic confusion matrix",body)
    keys = ["accuracy","precision","recall","f1","specificity","fpr"]
    categories("metrics","Held-out operating points",keys,
               {k:[h[k]["metrics"][i] for i in keys] for k in names},"Proportions at seed 42")
    rows = [r for r in h["rows"] if r["seed"] == 42]
    y,s = (np.concatenate([r[k] for r in rows]) for k in ("y","scores"))
    bins = np.linspace(.3,.85,56)
    hist = {label:np.histogram(s[y==j],bins)[0] for j,label in enumerate(("Unshifted","Shifted"))}
    plot("scores","Score distributions | counts per bin",bins[:-1]+.005,hist,
         "Isolation score, bin width 0.01",top=max(max(a) for a in hist.values())*1.05)
    fpr,tpr,_ = roc_curve(y,s)
    plot("roc","Held-out ROC | one ranking shared by both policies",fpr,{"True-positive rate":tpr},"False-positive rate")
    precision,recall,_ = precision_recall_curve(y,s)
    plot("pr","Held-out precision–recall | one shared ranking",recall,{"Precision":precision},"Recall")
    cuts = [r for r in dev["search"] if r["config"]["cutoff"]]
    plot("threshold","Validation trade-off",[r["config"]["cutoff"] for r in cuts],
         {k:[r["metrics"][k] for r in cuts] for k in ("fpr","recall")},"Strict score cutoff")
    for field,key in [("n","history"),("profile","profiles")]:
        groups = h["original"]["groups"][field]
        for metric in ("fpr","recall"):
            categories(key+"_"+metric,"Held-out "+metric.upper()+" by "+field,
                       [i.split("-")[-1] for i in groups],
                       {k:[h[k]["groups"][field][i][metric] for i in groups] for k in names},
                       "History size" if field=="n" else "Synthetic profile ID")
    categories("sensitivity","Validation structural screen | n = 200",
               ["base","200 trees","300 trees","500 trees","50%","75%","100%","2 features","bootstrap","scaled"],
               {k:[np.mean([r["metrics"][k] for r in d["trials"]]) for d in dev["screening"]]
                for k in ("fpr","recall")},"Percentages denote max_samples")
    for key in ("fit","score","total"):
        series = {k:[r["ms"][key]["median"] for r in perf if r["name"]==k] for k in names}
        categories("latency_"+key,"Median "+key+" latency in milliseconds",
                   [str(r["n"]) for r in perf[::2]],series,"Earlier eligible observations",
                   top=max(max(v) for v in series.values())*1.1)

