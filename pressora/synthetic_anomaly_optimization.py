"""Offline synthetic experiments only. No production settings or patient storage."""
import argparse
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.metrics import auc, precision_recall_curve, roc_auc_score

ROOT = Path("docs/phase12a")
SIZES = (30, 50, 100, 200, 500, 1000)
SEEDS = (42, 73, 101)
PARTS = {"validation": (12001, 6), "heldout": (94007, 12)}
CATEGORIES = ("ordinary", "edge", "systolic", "diastolic", "pulse", "combined",
              "combination", "broken", "gradual")
OFFSETS = ("auto", .01, .025, .05, .10, .15)
CUTS = tuple(i/100 for i in range(50, 71))
ENV = dict(python=platform.python_version(), numpy=np.__version__, sklearn=sklearn.__version__,
           system=platform.platform(), cpu=platform.processor())


def save(name, obj):
    (ROOT / (name + ".json")).write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf8")


def read(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


@dataclass(frozen=True)
class Config:
    trees: int = 100
    samples: str | float = "auto"
    features: int | float = 1.0
    bootstrap: bool = False
    robust: bool = False
    contamination: str | float = "auto"
    cutoff: float | None = None


BASE = Config()
VARIANTS = [BASE, *(Config(trees=k) for k in (200, 300, 500)),
            *(Config(samples=k) for k in (.5, .75, 1.0)),
            Config(features=2), Config(bootstrap=True), Config(robust=True)]


def dataset(part, patient, n):
    """Each row is a separate event. Prefix histories are nested within profile."""
    root, count = PARTS[part]
    if not 0 <= patient < count or n < 30:
        raise ValueError("Invalid study profile or history length")
    profile, train, probe = [np.random.default_rng([root, patient, k]) for k in range(3)]
    center = profile.integers([122, 58, 62], [150, 78, 91])
    scale = np.array([4, 3, 4]) * (1, 1.65)[patient % 2]
    shape = ("normal", "uniform", "skew")[patient % 3]
    rho = (.15, .85, .55, .85, .15, .55)[patient % 6]
    stress = ("clean", "repeat", "outliers", "clean", "repeat", "outliers")[patient % 6]

    def draw(rng, size, start):
        if shape == "normal":
            z = rng.standard_normal((size, 3))
        if shape == "uniform":
            z = rng.uniform(-1.732, 1.732, (size, 3))
        if shape == "skew":
            z = rng.exponential(size=(size, 3)) - 1
        z[:, 1] = rho*z[:, 0] + np.sqrt(1-rho**2)*z[:, 1]
        z[:, 2] += .45*np.sin(np.arange(start, start+size)*np.pi/7)
        return z

    def values(z):
        x = np.rint(center + scale*z).astype(int)
        valid = (x[:, 0] > x[:, 1]) & (x.min(axis=1) > 0)
        if not valid.all():
            raise ValueError("Invalid synthetic draw")
        return x

    hist = draw(train, n, 0)
    if stress == "repeat":
        hist[1::5] = hist[0]
    if stress == "outliers":
        hist[::40, 0] += 5
    z = draw(probe, 168, n)
    group = np.repeat(CATEGORIES, [64, 20]+[12]*7)
    sign = np.tile([-1, 1], 84)
    mag = np.tile([2, 2, 5, 5], 42)
    for i in range(64, 168):
        k = group[i]
        delta = sign[i]*mag[i]
        if k == "edge":
            z[i, i % 3] = sign[i]*1.6
        elif k in CATEGORIES[2:5]:
            z[i, CATEGORIES.index(k)-2] += delta
        elif k == "combined":
            z[i] += delta
        elif k == "combination":
            z[i, [0, 2]] = [delta*.7, -delta*.7]
        elif k == "broken":
            z[i, :2] = [delta*.65, -delta*.65]
        else:
            z[i, 0] += (i-155)/3
    meta = dict(profile=f"{part}-{patient}", n=n, shape=shape, rho=rho, stress=stress,
                variability=("lower", "higher")[patient % 2], center=center.tolist())
    return values(hist), values(z), group, meta


def transform(x, q, robust):
    if robust:
        med = np.median(x, axis=0)
        width = np.maximum(1, np.diff(np.percentile(x, [25, 75], axis=0), axis=0)[0])
        x, q = (x-med)/width, (q-med)/width
    return x.astype("f"), q.astype("f")


def run_model(x, q, cfg, seed):
    if len(x) < 30 or not np.any(x.astype("f") != x[0].astype("f")):
        raise ValueError("INSUFFICIENT_DATA")
    start = perf_counter()
    x, q = transform(x, q, cfg.robust)
    fit = perf_counter()
    model = IsolationForest(n_estimators=cfg.trees, max_samples=cfg.samples,
                            max_features=cfg.features, bootstrap=cfg.bootstrap,
                            contamination=cfg.contamination, random_state=seed, n_jobs=1).fit(x)
    scoring = perf_counter()
    scores = -model.score_samples(q)
    limit = -float(model.offset_) if cfg.cutoff is None else cfg.cutoff
    flags = scores > limit
    end = perf_counter()
    return scores, flags, model, dict(fit=(scoring-fit)*1000, score=(end-scoring)*1000,
                                      total=(end-start)*1000)


def metrics(y, pred, scores=None, weights=None):
    y, p = np.asarray(y, bool), np.asarray(pred, bool)
    counts = np.bincount(y.astype(int)*2+p, weights=weights, minlength=4).tolist()
    tn, fp, fn, tp = counts

    def div(a, b):
        return a/b if b else None

    result = dict(tn=tn, fp=fp, fn=fn, tp=tp, accuracy=div(tp+tn, sum(counts)),
                  precision=div(tp, tp+fp), recall=div(tp, tp+fn), specificity=div(tn, tn+fp),
                  fpr=div(fp, tn+fp), fnr=div(fn, fn+tp), f1=div(2*tp, 2*tp+fp+fn),
                  balanced=None, roc_auc=None, pr_auc=None)
    if tp+fn and tn+fp:
        result["balanced"] = (result["recall"]+result["specificity"])/2
        if scores is not None:
            pr, rec, _ = precision_recall_curve(y, scores, sample_weight=weights)
            result.update(roc_auc=float(roc_auc_score(y, scores, sample_weight=weights)),
                          pr_auc=float(auc(rec, pr)))
    return result


def labels(group):
    return ~np.isin(group, CATEGORIES[:2])


def original():
    from pressora.synthetic_verification import holdouts
    from pressora.synthetic_anomalies import CONTEXT, detect, fixture
    t = perf_counter()
    h = holdouts()
    elapsed = perf_counter()-t
    result = detect(CONTEXT, fixture())
    h.update(seconds=elapsed, version=result.algorithm_version, config=result.parameters)
    return h


def baseline(h):
    rows = h["trials"]
    h["metrics"] = metrics([r["expected"] for r in rows], [r["flagged"] for r in rows],
                           [r["score"] for r in rows])
    assert h["confusion_matrix"] == [[5, 15], [0, 20]]
    h.update(environment=ENV, training_seed=605, probe_seed=1212)
    save("baseline", h)


def digest():
    return sha256((ROOT/"experiment_protocol.md").read_bytes()).hexdigest()


def loss(m, spread):
    return m["fpr"] + m["fnr"] + 2*max(0, m["fpr"]-.10) + .5*spread


def develop():
    if (ROOT/"heldout_evaluation.json").exists():
        raise FileExistsError("Use a clean reproduction folder. Final evidence is sealed.")
    screen = []
    for cfg in VARIANTS:
        rows = []
        for p in range(6):
            x, q, g, meta = dataset("validation", p, 200)
            s, flags, _, ms = run_model(x, q, cfg, 42)
            rows.append(dict(patient=p, ms=ms, metrics=metrics(labels(g), flags, s)))
        screen.append(dict(config=asdict(cfg), trials=rows))
    trials = []
    for p in range(6):
        for n in SIZES:
            x, q, g, meta = dataset("validation", p, n)
            for seed in SEEDS[:2]:
                s, _, model, ms = run_model(x, q, BASE, seed)
                train_scores = -model.score_samples(x.astype("f"))
                trials.append((p, n, seed, labels(g), s, train_scores, ms))
    search = []
    configs = [Config(contamination=v) for v in OFFSETS]+[Config(cutoff=v) for v in CUTS]
    for cfg in configs:
        blocks = []
        for p, n, seed, y, s, train, ms in trials:
            c = cfg.cutoff or (.5 if cfg.contamination == "auto" else
                              float(-np.percentile(-train, 100*cfg.contamination)))
            blocks.append((y, s > c, s))
        m = metrics(*map(np.concatenate, zip(*blocks)))
        profiles = [metrics(*map(np.concatenate, zip(*blocks[i:i+12]))) for i in range(0,72,12)]
        spread = float(np.std([v["fpr"] for v in profiles]))
        search.append(dict(config=asdict(cfg), metrics=m, profiles=profiles, sd=spread,
                           loss=loss(m, spread)))
    win = min(search, key=lambda item: item["loss"])
    save("hyperparameter_results", dict(environment=ENV, screening=screen, search=search,
         timings=[dict(patient=p, n=n, seed=seed, ms=ms) for p,n,seed,_,_,_,ms in trials]))
    save("selected_configuration", dict(**win, version="experimental-12A.1", production="6.0",
         protocol=digest(), partitions=PARTS, seeds=SEEDS, sizes=SIZES,
         rationale="Minimum prespecified validation loss on the unchanged raw forest."))
    print(win["config"], win["metrics"])


def selected():
    record = read("selected_configuration")
    if record["protocol"] != digest():
        raise ValueError("Protocol changed")
    return Config(**record["config"])


def summarize(rows, name):
    y, pred, score = [np.concatenate([row[k] for row in rows]) for k in ("y", name, "scores")]
    return dict(**metrics(y, pred, score), score_sd=float(score.std()))


def evaluate():
    cfg = selected()
    if (ROOT/"heldout_evaluation.json").exists():
        raise FileExistsError("Final evaluation already exists")
    rows = []
    for p in range(PARTS["heldout"][1]):
        for n in SIZES:
            x, q, group, meta = dataset("heldout", p, n)
            for seed in SEEDS:
                s, old, model, ms = run_model(x, q, BASE, seed)
                if cfg.contamination != "auto":
                    threshold = -np.percentile(model.score_samples(x.astype("f")), 100*cfg.contamination)
                else:
                    threshold = cfg.cutoff or .5
                rows.append(dict(**meta, seed=seed, scores=s.tolist(), threshold=float(threshold),
                                 y=labels(group).tolist(), original=old.tolist(),
                                 candidate=(s > threshold).tolist(), fit_ms=ms["fit"]))
    primary = [r for r in rows if r["seed"] == 42]
    result = dict(environment=ENV, selection=read("selected_configuration"), rows=rows)
    a, b, y = (np.concatenate([r[k] for r in primary]) for k in ("original","candidate","y"))
    pairs = metrics(a == y, b == y)
    result["paired"] = dict(both_wrong=pairs["tn"], corrected=pairs["fp"],
                            newly_wrong=pairs["fn"], both_right=pairs["tp"])
    for name in ("original", "candidate"):
        groups = {}
        for field in ("profile", "n", "seed", "shape", "stress", "rho", "variability"):
            pool = rows if field == "seed" else primary
            groups[field] = {str(key): summarize([r for r in pool if r[field] == key], name)
                             for key in sorted({r[field] for r in pool})}
        pred = np.concatenate([r[name] for r in primary])
        scores = np.concatenate([r["scores"] for r in primary])
        idx = np.arange(len(y)) % 168
        masks = {k: group[idx] == k for k in CATEGORIES}
        for key, mask in dict(positive=idx%2 == 1, negative=idx%2 == 0,
                              moderate=idx%4 < 2, large=idx%4 >= 2).items():
            masks[key] = mask & (idx >= 84) & (idx < 156)
        groups["type"] = {key: metrics(y[m], pred[m]) for key,m in masks.items()}
        groups["prevalence"] = {str(rate): metrics(y, pred, scores,
            np.where(y, rate/y.sum(), (1-rate)/(~y).sum())) for rate in (.01,.05,.1,.5)}
        rng = np.random.default_rng(126)
        draws = []
        for _ in range(500):
            ix = rng.choice(12, 12)
            draws.append(metrics(y.reshape(12,-1)[ix].ravel(), pred.reshape(12,-1)[ix].ravel()))
        ci = {k: np.percentile([d[k] for d in draws], [2.5,97.5]).tolist()
              for k in ("accuracy","precision","recall","fpr","f1")}
        errors = []
        for is_positive in (False, True):
            for i in np.flatnonzero((y != pred) & (y == is_positive))[:3]:
                r = primary[i//168]
                p = int(r["profile"].split("-")[-1])
                _, query, g, _ = dataset("heldout", p, r["n"])
                errors.append(dict(profile=p, n=r["n"], index=int(i%168), category=str(g[i%168]),
                                   values=query[i%168].tolist(), score=float(scores[i]),
                                   predicted=bool(pred[i])))
        result[name] = dict(metrics=summarize(primary,name), groups=groups, ci95=ci, errors=errors)
        print(name, result[name]["metrics"])
    save("heldout_evaluation", result)


def performance():
    from datetime import timedelta
    from pressora.synthetic_performance import peak
    from pressora.synthetic_anomalies import CONTEXT, START, MeasurementMemory, DynamicMemory
    from pressora.agent.anomaly_detection import build_dataset
    output = []
    for n in (30, 100, 1000, 5000, 10000):
        x, q, _, _ = dataset("validation", 0, n)
        rows = []
        for i, values in enumerate(np.vstack((x, q[:1])).tolist()):
            at = START + timedelta(minutes=i)
            rows.append(MeasurementMemory(i+1, *values, at, at))
        memory = DynamicMemory(tuple(rows), (), patient_id=1)
        for name, cfg in (("original", BASE), ("candidate", selected())):
            times = []
            for rep in range(8):
                t = perf_counter()
                data = build_dataset(CONTEXT, memory)
                assert data.training_ids == tuple(range(1,n+1))
                _, _, _, ms = run_model(np.asarray(data.features), q[:1], cfg, 42)
                ms["total"] = 1000*(perf_counter()-t)
                if rep:
                    times.append(ms)
            summary = {k: dict(zip(("median","p95"), np.percentile([v[k] for v in times],
                               [50,95]).tolist())) for k in times[0]}
            output.append(dict(name=name,n=n,ms=summary, samples=times,peak_kib=peak()))
    save("performance", dict(environment=ENV, runs=output))


def diagnosis():
    from pressora.synthetic_anomalies import fixture, CONTEXT
    from pressora.agent.anomaly_detection import build_dataset
    x = np.array(build_dataset(CONTEXT, fixture()).features)
    q = np.array([v["query"] for v in read("baseline")["trials"]])
    rows = []
    for n in SIZES+(64,):
        from random import Random
        rng = Random(605)
        xx = np.array([[118+rng.randint(-6,6),76+rng.randint(-4,4),72+rng.randint(-5,5)]
                       for _ in range(n)])
        if n == 64:
            assert np.array_equal(xx, x)
        for seed in SEEDS:
            scores, flags, model, _ = run_model(xx, q, BASE, seed)
            assert np.array_equal(flags, model.predict(q) == -1)
            assert np.allclose(.5-scores, model.decision_function(q))
            if n == 64 and seed == 42:
                assert np.allclose(scores, [v["score"] for v in read("baseline")["trials"]])
            rows.append(dict(n=n,seed=seed,fp=int(flags[:20].sum()),tp=int(flags[20:].sum()),
                             fp59=int((scores[:20]>.59).sum()),tp59=int((scores[20:]>.59).sum()),
                             training_flags=int((model.predict(xx)==-1).sum())))
    save("diagnosis",dict(unique_training=len(np.unique(x,axis=0)),correlation=np.corrcoef(x.T).tolist(),
                          unique_queries=len(np.unique(q,axis=0)),runs=rows))


def main():
    global ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["baseline","development","heldout","performance","charts"])
    parser.add_argument("--output", type=Path, default=ROOT)
    args = parser.parse_args()
    source = ROOT
    ROOT = args.output
    ROOT.mkdir(parents=True, exist_ok=True)
    if args.stage == "baseline":
        if ROOT.resolve() != source.resolve():
            from shutil import copyfile
            copyfile(source/"experiment_protocol.md", ROOT/"experiment_protocol.md")
        baseline(original())
        diagnosis()
    elif args.stage == "development":
        develop()
    elif args.stage == "heldout":
        evaluate()
    elif args.stage == "performance":
        performance()
    else:
        from pressora.synthetic_anomaly_charts import render
        render(ROOT)


if __name__ == "__main__":
    main()

