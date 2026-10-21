"""Post hoc robustness of the human-error assumptions (docs/posthoc_astra_plan.md P1).

Post hoc: added after the external-validation results were seen. Reference scoring outside
PROTOCOL.md 12.1; the procedures are strategy 1 (``human_llm_union``, PROTOCOL.md 10.5) and the
comparator ``dual_human``. No output here decides pass or fail, and nothing rewrites the stored
replay. Random numbers come from master seed 20260719 through ``SeedSequence``.

Commands
--------
p1a        P1a grid of human sensitivity x specificity x error correlation, with P1b (realised
           dependence between the human and Jev misses) from the same draws.
p1c        P1c within-study sharing of each human's own noise (independent, half, full).
p1d        P1d review-to-review heterogeneity of the human sensitivity (Beta, mean 0.87).
p1e        P1e exact pass probability under independence (Poisson-binomial), no draws.
p1f        P1f strategies 2a, 2b and 3 with the same imperfect human, rep 0 only.
summarize  turn the per-rep CSVs into the summary tables.

Every command appends one CSV row per unit as soon as it is computed and skips rows already
present when restarted. ``manifest.json`` in the output folder records the input hashes.
"""

import argparse
import csv
import json
import math
import multiprocessing
import time
import zlib
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from scipy.stats import beta as beta_dist
from scipy.stats import binom, rankdata

from . import compare, readdepth, runner, validation
from .external61 import study_mapping
from .human_arms import run_human_arm
from .questions import _write
from .readdepth import _csv, _hash, _json, _print_table
from .replay import load_scores
from .runner import MASTER_SEED, git_revision
from .synth import Dataset, HumanParams, draw_humans

PLAN = "docs/posthoc_astra_plan.md"
THRESHOLD = 0.3
REPS = 200
MAX_FAILS = 2  # a run passes when at most this many reviews have final sensitivity below 0.95
H_SE = (0.75, 0.80, 0.87, 0.90, 0.95, 0.98)
H_SP = (0.80, 0.95, 0.98, 0.995)
# (rho_hl, rho_hh): human with the model, human with human (plan P1a)
CORRELATIONS = {"none": (0.0, 0.0), "weak": (0.25, 0.25),
                "primary": (0.5, 0.25), "strong": (0.75, 0.5)}
PROCEDURES = ("human_llm_union", "dual_human")
SHARE_MODES = ("independent", "half", "full")
SHARE_PROBABILITY = 0.5
HETERO_SD = (0.0, 0.05, 0.10)
MEAN_H_SE = 0.87
PRIMARY_H_SP = 0.80
P1C_CORRELATIONS = ("none", "primary")
P1F_CORRELATIONS = ("none", "primary")
P1F_PROCEDURES = ("s2a_hybrid", "s2b_adaptive", "s3_readdepth_round1",
                  "s3_readdepth_round2", "s3_readdepth_round3")
EVENT_ARMS = ("hybrid_fixed", "adaptive_stratified")
EVENT_NAMES = {"hybrid_fixed": "s2a_hybrid", "adaptive_stratified": "s2b_adaptive"}

MAIN_COLUMNS = ["analysis", "config", "h_se", "h_sp", "corr", "sd", "share", "rep", "procedure",
                "level", "reviews", "fails", "passed", "misses", "r_total",
                "fulltext_share_median", "h1_sens_final"]
MAIN_KEY = ("config", "rep", "procedure", "level")
P1B_COLUMNS = ["config", "h_se", "h_sp", "corr", "rep", "n_final", "jev_miss", "human_miss",
               "both_miss", "p_human_miss_given_jev_miss", "phi", "h1_sens_final"]
P1B_KEY = ("config", "rep")
P1F_COLUMNS = ["config", "corr", "rep", "review", "procedure", "n", "r_final", "tp_final",
               "fn_final", "unique_human", "effort_one_human", "fail"]
P1F_KEY = ("config", "rep", "review", "procedure")
P1E_COLUMNS = ["h_se", "reviews", "analytic_pass_prob", "analytic_expected_fails"]
P1E_REVIEW_COLUMNS = ["h_se", "review", "r_final", "jev_miss", "fail_prob"]


def corr_name(name):
    if name not in CORRELATIONS:
        raise ValueError(f"unknown correlation: {name}")
    return CORRELATIONS[name]


def human_params(h_se, h_sp, corr):
    rho_hl, rho_hh = corr_name(corr)
    return HumanParams(h_se=h_se, h_se_ta=h_se, h_sp=h_sp, rho_hl=rho_hl, rho_hh=rho_hh)


def grid_configs(h_se=H_SE, h_sp=H_SP, corr=tuple(CORRELATIONS)):
    """P1a settings; the config id is stable and carries every grid coordinate."""
    return [dict(id=f"se{se:g}_sp{sp:g}_corr-{c}", h_se=se, h_sp=sp, corr=c, sd="", share="")
            for c in corr for sp in h_sp for se in h_se]


def share_configs(corr=P1C_CORRELATIONS, modes=SHARE_MODES):
    """P1c settings: human sensitivity 0.87 and specificity 0.80."""
    return [dict(id=f"se{MEAN_H_SE:g}_sp{PRIMARY_H_SP:g}_corr-{c}_share-{m}", h_se=MEAN_H_SE,
                 h_sp=PRIMARY_H_SP, corr=c, sd="", share=m) for c in corr for m in modes]


def hetero_configs(corr=P1C_CORRELATIONS, sds=HETERO_SD):
    """P1d settings: mean sensitivity 0.87 with Beta standard deviation sd, specificity 0.80."""
    return [dict(id=f"sd{sd:g}_corr-{c}", h_se=MEAN_H_SE, h_sp=PRIMARY_H_SP, corr=c, sd=sd, share="")
            for c in corr for sd in sds]


def strategy_configs(corr=P1F_CORRELATIONS):
    """P1f settings; ``perfect`` reveals the recorded label and must reproduce the stored runs."""
    rows = [dict(id=f"se{MEAN_H_SE:g}_sp{PRIMARY_H_SP:g}_corr-{c}", corr=c) for c in corr]
    return rows + [dict(id="perfect", corr="none")]


class Noise:
    """Stands in for the generator inside ``draw_humans``, handing back stored normal draws."""

    def __init__(self, *arrays):
        self.arrays = list(arrays)

    def standard_normal(self, n):
        array = self.arrays.pop(0)
        if len(array) != n:
            raise ValueError("stored noise has the wrong length")
        return array


@dataclass(frozen=True)
class Base:
    """The draws of ``dataset_from_scores`` that do not depend on the human parameters."""

    n: int
    labels: np.ndarray
    final: np.ndarray
    positive: np.ndarray
    forced: np.ndarray | None
    output: np.ndarray
    score: np.ndarray
    u_llm: np.ndarray
    e1: np.ndarray
    e2: np.ndarray


def draw_base(scores, threshold, rng):
    """Replicate the stream of ``replay.dataset_from_scores`` up to the human noise.

    The steps and their order are those of ``dataset_from_scores``; the tests compare every
    field of the resulting dataset with that function. ``humans`` can then be redrawn for
    other parameters from the same u_llm, e1 and e2.
    """
    labels = scores.label if scores.label_ta is None else scores.label_ta
    n = len(labels)
    output = np.where(np.isnan(scores.p), 1.0, scores.p)
    score = output + rng.random(n) * 1e-9
    u_llm = np.empty(n)
    for mask in (scores.label, labels & ~scores.label, ~labels):
        size = int(mask.sum())
        if size:
            u_llm[mask] = 1 - (rankdata(score[mask], method="ordinal") - rng.random(size)) / size
    e1 = rng.standard_normal(n)
    e2 = rng.standard_normal(n)
    forced = np.isnan(scores.p) if np.isnan(scores.p).any() else None
    positive = scores.p >= threshold
    if forced is not None:
        positive = positive | forced
    return Base(n, labels, scores.label, positive, forced, output, score, u_llm, e1, e2)


def dataset_for(base, params, e1=None, e2=None):
    """Dataset of ``dataset_from_scores`` for these parameters, optionally with other noise."""
    noise = Noise(base.e1 if e1 is None else e1, base.e2 if e2 is None else e2)
    human1, human2 = draw_humans(base.labels, base.final, base.u_llm, params, noise)
    return Dataset(base.n, base.labels, base.positive, base.score, int(base.labels.sum()),
                   base.final, int(base.final.sum()), human1, human2,
                   filter_score=base.output, forced=base.forced)


def stream(tag, review, rep, master_seed):
    """A generator that is separate from the replay streams of the record-level draws."""
    key = (zlib.crc32(tag.encode("utf-8")), zlib.crc32(review.encode("utf-8")), rep)
    return np.random.default_rng(np.random.SeedSequence(master_seed, spawn_key=key))


def review_h_se(review, rep, sd, master_seed, mean=MEAN_H_SE):
    """P1d: this review's human sensitivity in this rep; sd 0 gives the mean exactly.

    One uniform per (review, rep) is drawn from its own stream and mapped through the Beta
    quantile function, so every sd and every correlation setting shares the same uniform.
    """
    if sd == 0:
        return mean
    k = mean * (1 - mean) / sd**2 - 1
    if k <= 0:
        raise ValueError("sd too large for a Beta distribution with this mean")
    u = stream("posthoc_astra_p1d", review, rep, master_seed).random()
    return float(beta_dist.ppf(u, mean * k, (1 - mean) * k))


def study_layout(ids, studies):
    """Record positions per study, and the study that supplies each record's shared noise.

    A record that belongs to several studies takes the first study in sorted order.
    Records outside every study keep their own noise (group -1).
    """
    lookup = {rid: i for i, rid in enumerate(ids)}
    names = sorted(studies)
    members = [np.array(sorted(lookup[rid] for rid in studies[name]), dtype=np.intp) for name in names]
    group = np.full(len(ids), -1, dtype=np.intp)
    for code, positions in enumerate(members):
        free = positions[group[positions] < 0]
        group[free] = code
    codes = np.concatenate([np.full(len(p), c, dtype=np.intp) for c, p in enumerate(members)]
                           ) if members else np.zeros(0, dtype=np.intp)
    positions = np.concatenate(members) if members else np.zeros(0, dtype=np.intp)
    return dict(names=names, group=group, codes=codes, positions=positions, count=len(names))


def shared_noise(base, layout, mode, review, rep, master_seed):
    """P1c: share each human's own noise within a study (plan P1c).

    Human 1's own noise is e1 and human 2's is e2. A record in a study takes the study's draw
    with probability 0.5 (half) or always (full); ``independent`` returns e1 and e2 unchanged.
    The shared draws and the coin flips come from a separate stream and do not depend on the
    mode, so the modes are paired. The model term and the marginals are unchanged because the
    shared draw is standard normal. ``full`` shares each human's own noise term only; with a
    non-zero human-LLM correlation the decisions within a study can still differ, because the LLM
    term differs per report (this is the design of P1c).
    """
    if mode not in SHARE_MODES:
        raise ValueError(f"unknown sharing mode: {mode}")
    rng = stream("posthoc_astra_p1c", review, rep, master_seed)
    count = layout["count"]
    s1, s2 = rng.standard_normal(count), rng.standard_normal(count)
    c1, c2 = rng.random(base.n), rng.random(base.n)
    if mode == "independent":
        return base.e1, base.e2
    group = layout["group"]
    member = group >= 0
    safe = np.where(member, group, 0)
    if mode == "half":
        take1, take2 = member & (c1 < SHARE_PROBABILITY), member & (c2 < SHARE_PROBABILITY)
    else:
        take1, take2 = member, member
    e1 = np.where(take1, s1[safe] if count else 0.0, base.e1)
    e2 = np.where(take2, s2[safe] if count else 0.0, base.e2)
    return e1, e2


def study_found(layout, mask):
    """Number of studies with at least one included report, as in ``study_counts``."""
    if not layout["count"]:
        return 0
    hits = np.bincount(layout["codes"], weights=mask[layout["positions"]], minlength=layout["count"])
    return int((hits > 0).sum())


def is_fail(tp, r):
    return 20 * tp < 19 * r


def summarise_items(items):
    """Fails, misses and the median full-text share over (tp, r, advanced, n) per review."""
    fails = sum(1 for tp, r, _, _ in items if r and is_fail(tp, r))
    return dict(reviews=sum(1 for _, r, _, _ in items if r), fails=fails, passed=int(fails <= MAX_FAILS),
                misses=sum(r - tp for tp, r, _, _ in items), r_total=sum(r for _, r, _, _ in items),
                fulltext_share_median=float(np.median([a / n for _, _, a, n in items])))


def main_row(analysis, config, rep, procedure, level, items, h1):
    row = dict(analysis=analysis, config=config["id"], h_se=config["h_se"], h_sp=config["h_sp"],
               corr=config["corr"], sd=config["sd"], share=config["share"], rep=rep,
               procedure=procedure, level=level, h1_sens_final=h1)
    row.update(summarise_items(items))
    return row


def contingency(bases, datasets):
    """P1b counts among final inclusions, pooled over reviews."""
    both = human_only = jev_only = neither = hits = finals = 0
    for review, base in bases.items():
        final = base.final
        jev = final & ~base.positive
        human = final & ~datasets[review].human1
        both += int((jev & human).sum())
        human_only += int((human & ~jev).sum())
        jev_only += int((jev & ~human).sum())
        neither += int((final & ~jev & ~human).sum())
        hits += int((final & datasets[review].human1).sum())
        finals += int(final.sum())
    return both, human_only, jev_only, neither, hits, finals


def p1b_row(config, rep, counts):
    both, human_only, jev_only, neither, hits, finals = counts
    jev = both + jev_only
    human = both + human_only
    spread = math.sqrt(jev * (human_only + neither) * human * (jev_only + neither))
    phi = (both * neither - human_only * jev_only) / spread if spread else None
    return dict(config=config["id"], h_se=config["h_se"], h_sp=config["h_sp"], corr=config["corr"],
                rep=rep, n_final=finals, jev_miss=jev, human_miss=human, both_miss=both,
                p_human_miss_given_jev_miss=both / jev if jev else None, phi=phi,
                h1_sens_final=hits / finals if finals else None)


class Context:
    """Inputs of one process: scores, the review selection, the study mapping when needed."""

    def __init__(self, scores_a, review_list, threshold=THRESHOLD, master_seed=MASTER_SEED,
                 reviews=None, mapping_args=None, mapping=None, extra=None):
        self.scores = load_scores(scores_a)
        expected = validation.review_list(review_list)
        chosen = sorted(expected)[:reviews] if reviews else sorted(expected)
        for review in chosen:
            if review not in self.scores:
                raise ValueError(f"review missing from the scores: {review}")
            s = self.scores[review]
            counts = (len(s.ids), int(s.label.sum()), int((s.label if s.label_ta is None else s.label_ta).sum()))
            if counts != expected[review]:
                raise ValueError(f"review list counts differ from the scores: {review}")
        self.reviews = chosen
        self.threshold = threshold
        self.master_seed = master_seed
        self.extra = extra or {}
        self.mapping = mapping
        if mapping is None and mapping_args is not None:
            self.mapping = study_mapping(review_list, mapping_args["dataset"], mapping_args["bench_root"],
                                         self.scores)[0]
        self.layouts = {}
        self._rep = None
        self._bases = None

    def bases(self, rep):
        if self._rep != rep:
            self._bases = {}
            for review in self.reviews:
                rng = runner.replay_dataset_rng(f"replay_{review}", rep, self.master_seed)
                self._bases[review] = draw_base(self.scores[review], self.threshold, rng)
            self._rep = rep
        return self._bases

    def layout(self, review):
        if review not in self.layouts:
            self.layouts[review] = study_layout(self.scores[review].ids, self.mapping[review])
        return self.layouts[review]


def arm_items(datasets):
    """Per-procedure (tp_final, r_final, advanced, n) lists, plus the masks of each arm."""
    items = {procedure: [] for procedure in PROCEDURES}
    for ds in datasets.values():
        for procedure in PROCEDURES:
            ev = run_human_arm(procedure, ds)
            items[procedure].append((ev["tp_final"], ev["r_final"], ev["advanced"], ds.n))
    return items


def h1_sensitivity(bases, datasets):
    hits = sum(int((b.final & datasets[r].human1).sum()) for r, b in bases.items())
    finals = sum(int(b.final.sum()) for b in bases.values())
    return hits / finals if finals else None


def unit_grid(ctx, rep, config):
    """One (config, rep) of P1a with its P1b row."""
    bases = ctx.bases(rep)
    params = human_params(config["h_se"], config["h_sp"], config["corr"])
    datasets = {review: dataset_for(base, params) for review, base in bases.items()}
    items = arm_items(datasets)
    h1 = h1_sensitivity(bases, datasets)
    rows = [main_row("p1a", config, rep, procedure, "report", items[procedure], h1) for procedure in PROCEDURES]
    return dict(main=rows, p1b=[p1b_row(config, rep, contingency(bases, datasets))])


def unit_hetero(ctx, rep, config):
    """One (config, rep) of P1d: a human sensitivity per review."""
    bases = ctx.bases(rep)
    datasets = {}
    for review, base in bases.items():
        h = review_h_se(review, rep, config["sd"], ctx.master_seed)
        datasets[review] = dataset_for(base, human_params(h, config["h_sp"], config["corr"]))
    items = arm_items(datasets)
    h1 = h1_sensitivity(bases, datasets)
    return dict(main=[main_row("p1d", config, rep, procedure, "report", items[procedure], h1)
                      for procedure in PROCEDURES])


def unit_share(ctx, rep, config):
    """One (config, rep) of P1c, at report level and at study level."""
    bases = ctx.bases(rep)
    params = human_params(config["h_se"], config["h_sp"], config["corr"])
    datasets, study_items = {}, {procedure: [] for procedure in PROCEDURES}
    for review, base in bases.items():
        layout = ctx.layout(review)
        e1, e2 = shared_noise(base, layout, config["share"], review, rep, ctx.master_seed)
        ds = dataset_for(base, params, e1, e2)
        datasets[review] = ds
        for procedure in PROCEDURES:
            mask = ds.human1 | (ds.llm_positive if procedure == "human_llm_union" else ds.human2)
            found = study_found(layout, mask)
            study_items[procedure].append((found, layout["count"], int(mask.sum()), ds.n))
    items = arm_items(datasets)
    h1 = h1_sensitivity(bases, datasets)
    rows = []
    for procedure in PROCEDURES:
        rows.append(main_row("p1c", config, rep, procedure, "report", items[procedure], h1))
        rows.append(main_row("p1c", config, rep, procedure, "study", study_items[procedure], h1))
    return dict(main=rows)


def expected_keys(analysis, config, rep, review=None):
    """Every (table, key) a unit must have written, used to skip finished units on restart."""
    if analysis == "p1f":
        return [("p1f", (config["id"], str(rep), review, p)) for p in P1F_PROCEDURES]
    levels = ("report", "study") if analysis == "p1c" else ("report",)
    keys = [("main", (config["id"], str(rep), p, level)) for p in PROCEDURES for level in levels]
    if analysis == "p1a":
        keys.append(("p1b", (config["id"], str(rep))))
    return keys


class Sink:
    """Append-only CSV with a key set; a torn last line from an interrupted write is dropped."""

    def __init__(self, path, columns, key):
        self.path, self.columns, self.key = Path(path), columns, key
        self.seen = set()
        if self.path.is_file():
            raw = self.path.read_bytes()
            if raw and not raw.endswith(b"\n"):
                self.path.write_bytes(raw[:raw.rfind(b"\n") + 1])
            rows = _csv(self.path)
            with self.path.open(newline="", encoding="utf-8") as handle:
                header = next(csv.reader(handle), None)
            if header != columns:
                raise ValueError(f"column mismatch in {self.path}")
            self.seen = {tuple(row[k] for k in key) for row in rows}
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("w", newline="", encoding="utf-8") as handle:
                csv.DictWriter(handle, fieldnames=columns).writeheader()

    def add(self, rows):
        fresh = [r for r in rows if tuple(str(r[k]) for k in self.key) not in self.seen]
        if not fresh:
            return 0
        with self.path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=self.columns)
            for row in fresh:
                writer.writerow({k: "" if row[k] is None else row[k] for k in self.columns})
            handle.flush()
        self.seen.update(tuple(str(r[k]) for k in self.key) for r in fresh)
        return len(fresh)


TABLES = {"p1a": {"main": ("p1a.csv", MAIN_COLUMNS, MAIN_KEY), "p1b": ("p1b.csv", P1B_COLUMNS, P1B_KEY)},
          "p1c": {"main": ("p1c.csv", MAIN_COLUMNS, MAIN_KEY)},
          "p1d": {"main": ("p1d.csv", MAIN_COLUMNS, MAIN_KEY)},
          "p1f": {"p1f": ("p1f.csv", P1F_COLUMNS, P1F_KEY)}}
UNITS = {"p1a": unit_grid, "p1c": unit_share, "p1d": unit_hetero}

_CONTEXT = None


def _init_worker(arguments):
    global _CONTEXT
    _CONTEXT = Context(**arguments)


def _run_task(task):
    analysis, rep, config, review = task
    start = time.perf_counter()
    if analysis == "p1f":
        tables = unit_strategies(_CONTEXT, config, review)
    else:
        tables = UNITS[analysis](_CONTEXT, rep, config)
    return task, tables, time.perf_counter() - start


def execute(analysis, tasks, out, arguments, workers, time_only=False):
    """Run tasks (in worker processes when asked) and append each result as it arrives."""
    sinks = {name: Sink(Path(out) / f, c, k) for name, (f, c, k) in TABLES[analysis].items()}
    pending = []
    for analysis_, rep, config, review in tasks:
        keys = expected_keys(analysis_, config, rep, review)
        if any(key not in sinks[table].seen for table, key in keys):
            pending.append((analysis_, rep, config, review))
    print(f"{analysis}: {len(pending)} of {len(tasks)} units to run", flush=True)
    if time_only:
        pending = pending[:1]
    if not pending:
        return 0
    written = 0

    def finish(result):
        nonlocal written
        task, tables, seconds = result
        if not time_only:
            for name, rows in tables.items():
                written += sinks[name].add(rows)
        print(f"{analysis}: rep {task[1]} {task[2]['id']}"
              f"{'' if task[3] is None else ' ' + task[3]}: {seconds:.2f} s", flush=True)

    if workers <= 1:
        _init_worker(arguments)
        for task in pending:
            finish(_run_task(task))
    else:
        with multiprocessing.get_context("spawn").Pool(workers, _init_worker, (arguments,)) as pool:
            for result in pool.imap_unordered(_run_task, pending):
                finish(result)
    print(f"{analysis}: {written} rows written", flush=True)
    return written


def decide(base, params):
    """Decision of human 1 for P1f: the same stream as the stored primary replay."""
    return dataset_for(base, params).human1


def substitute(ds, decision):
    """Dataset whose revealed label is the imperfect human's screening decision.

    ``final`` shrinks to the final inclusions the human accepted so that the oracle's subset
    rule holds. The strategy code is unchanged; scoring against the true final inclusions is
    done from the revealed mask, not from this dataset.
    """
    keep = ds.final & decision
    return replace(ds, labels=decision.copy(), final=keep, r=int(decision.sum()), r_final=int(keep.sum()))


def unit_strategies(ctx, config, review):
    """P1f for one (config, review): strategies 2a, 2b and 3 with the imperfect human 1.

    Events are replayed through ``runner.run_one`` and ``readdepth.Outcomes`` with a substitute
    dataset, so strategies.py, arms.py and the other modules are not edited.
    The sampled sizes of strategy 2 come from the stored runs (calib_batch) and the read
    depths of strategy 3 from the frozen readdepth table; neither is refitted.
    """
    scenario_id = f"replay_{review}"
    params = human_params(MEAN_H_SE, PRIMARY_H_SP, config["corr"])
    scenarios, datasets = compare.build_replay_set({review: ctx.scores[review]}, ctx.threshold,
                                                   ctx.master_seed, rep=0, human=params, missing="as_is")
    scenario, ds = scenarios[0], datasets[scenario_id]
    decision = ds.labels if config["id"] == "perfect" else ds.human1
    sub = substitute(ds, decision)
    batch = ctx.extra["calib_batch"][review]
    recorded = {}
    runs = runner.run_one(replace(scenario, calib_batch=batch, **compare.CONFIGS["protocol_v115"]), 0,
                          ctx.master_seed, EVENT_ARMS, dataset=sub, checked_callback=recorded.__setitem__)
    masks = {}
    for run in runs:
        mask = np.zeros(ds.n, dtype=bool)
        mask[recorded[run["arm"]]] = True
        masks[EVENT_NAMES[run["arm"]]] = mask
    outcomes = readdepth.Outcomes({scenario_id: sub})
    for rule, read_n in ctx.extra["read_n"][review].items():
        masks["s3_readdepth_" + rule] = outcomes.outcome(review, read_n, 0, keep_mask=True)["revealed_mask"]
    rows = []
    for procedure in P1F_PROCEDURES:
        mask = masks[procedure]
        tp = int((mask & decision & ds.final).sum())
        checked = int(mask.sum())
        if config["id"] == "perfect":
            stored = ctx.extra["stored"][review, procedure]
            if (stored["tp_final"], stored["unique_human"]) != (tp, checked):
                raise ValueError(f"perfect-human replay differs from the stored run: {procedure} {review}")
        rows.append(dict(config=config["id"], corr=config["corr"], rep=0, review=review,
                         procedure=procedure, n=ds.n, r_final=ds.r_final, tp_final=tp,
                         fn_final=ds.r_final - tp, unique_human=checked,
                         effort_one_human=checked / (2 * ds.n), fail=int(is_fail(tp, ds.r_final))))
    return dict(p1f=rows)


def strategy_inputs(runs_dir, readdepth_path, reviews):
    """Stored calib_batch, read depths and stored counts for the perfect-human check."""
    batch, stored = {}, {}
    names = {"hybrid_fixed": "s2a_hybrid", "adaptive_stratified": "s2b_adaptive"}
    for row in _csv(Path(runs_dir) / "runs.csv"):
        if row["config"] != "protocol_v115" or int(row["rep"]) != 0 or row["arm"] not in names:
            continue
        review = row["scenario_id"].removeprefix("replay_")
        batch.setdefault(review, set()).add(int(row["calib_batch"]))
        stored[review, names[row["arm"]]] = dict(tp_final=int(row["tp_final"]),
                                                 unique_human=int(row["unique_human"]))
    read_n = {}
    for row in _csv(readdepth_path):
        review = row["review"]
        read_n.setdefault(review, {})[row["rule"]] = int(row["read_n"])
        stored[review, "s3_readdepth_" + row["rule"]] = dict(tp_final=int(row["tp_final"]),
                                                             unique_human=int(row["unique_human"]))
    for review in reviews:
        if len(batch.get(review, ())) != 1 or set(read_n.get(review, ())) != {"round1", "round2", "round3"}:
            raise ValueError(f"stored calib_batch or read depths missing or ambiguous: {review}")
    return {r: next(iter(batch[r])) for r in reviews}, {r: read_n[r] for r in reviews}, stored


def analytic_review_rows(final, positive_by_review, h_se):
    """P1e per-review failure probability: X ~ Binomial(m, 1 - h_se), fail when 20 X > R."""
    rows = []
    for review, (r, m) in positive_by_review.items():
        if r == 0:
            continue
        rows.append(dict(h_se=h_se, review=review, r_final=r, jev_miss=m,
                         fail_prob=float(binom.sf(r // 20, m, 1 - h_se)) if m else 0.0))
    return rows


def poisson_binomial_cdf(probabilities, k=MAX_FAILS):
    """P(number of failures <= k), exact, for independent reviews."""
    pmf = np.array([1.0])
    for p in probabilities:
        pmf = np.convolve(pmf, [1 - p, p])
    return float(pmf[:k + 1].sum())


def analytic_pass(pairs, h_se, max_fails=MAX_FAILS):
    """Exact P(at most max_fails reviews fail) from (R, m) pairs under independence."""
    probabilities = [row["fail_prob"] for row in
                     analytic_review_rows(None, {i: pair for i, pair in enumerate(pairs)}, h_se)]
    return poisson_binomial_cdf(probabilities, max_fails), probabilities


def jev_misses(ctx):
    """(R, m) per review: final inclusions and the ones Jev misses (status not ok or p >= threshold)."""
    result = {}
    for review in ctx.reviews:
        s = ctx.scores[review]
        positive = np.isnan(s.p) | (s.p >= ctx.threshold)
        result[review] = (int(s.label.sum()), int((s.label & ~positive).sum()))
    return result


def run_analytic(ctx, out, h_se=H_SE):
    pairs = jev_misses(ctx)
    summary, per_review = [], []
    for value in h_se:
        pass_prob, probabilities = analytic_pass(list(pairs.values()), value)
        rows = analytic_review_rows(None, pairs, value)
        per_review.extend(rows)
        summary.append(dict(h_se=value, reviews=len(rows), analytic_pass_prob=pass_prob,
                            analytic_expected_fails=float(sum(probabilities))))
    _write(Path(out) / "p1e.csv", summary, columns=P1E_COLUMNS)
    _write(Path(out) / "p1e_reviews.csv", per_review, columns=P1E_REVIEW_COLUMNS)
    return summary


def read_rows(path):
    if not Path(path).is_file():
        return []
    return _csv(path)


def group_summary(rows, with_diff):
    """Summaries per (config, procedure, level) of p1a, p1c or p1d rows."""
    groups, by_rep = {}, {}
    for row in rows:
        groups.setdefault((row["config"], row["procedure"], row["level"]), []).append(row)
        by_rep[row["config"], row["rep"], row["procedure"], row["level"]] = row
    result = []
    for (config, procedure, level), group in groups.items():
        fails = np.array([int(r["fails"]) for r in group])
        misses = np.array([int(r["misses"]) for r in group])
        first = group[0]
        row = dict(analysis=first["analysis"], config=config, h_se=first["h_se"], h_sp=first["h_sp"],
                   corr=first["corr"], sd=first["sd"], share=first["share"], procedure=procedure,
                   level=level, reps=len(group), pass_prob=float(np.mean([int(r["passed"]) for r in group])),
                   fails_median=float(np.median(fails)), fails_min=int(fails.min()),
                   fails_max=int(fails.max()), misses_mean=float(misses.mean()),
                   fulltext_share_median=float(np.median([float(r["fulltext_share_median"]) for r in group])))
        diffs = []
        if with_diff and procedure == "human_llm_union":
            for r in group:
                other = by_rep.get((config, r["rep"], "dual_human", level))
                if other is not None:
                    diffs.append(int(r["misses"]) - int(other["misses"]))
        row["misses_diff_vs_dual_mean"] = float(np.mean(diffs)) if diffs else ""
        result.append(row)
    return result


SUMMARY_COLUMNS = ["analysis", "config", "h_se", "h_sp", "corr", "sd", "share", "procedure", "level",
                   "reps", "pass_prob", "fails_median", "fails_min", "fails_max", "misses_mean",
                   "fulltext_share_median", "misses_diff_vs_dual_mean"]


def p1b_summary(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["config"], []).append(row)
    result = []
    for config, group in groups.items():
        def values(name):
            return np.array([float(r[name]) for r in group if r[name] != ""])
        conditional, phi, sens = (values(n) for n in ("p_human_miss_given_jev_miss", "phi", "h1_sens_final"))
        result.append(dict(config=config, h_se=group[0]["h_se"], h_sp=group[0]["h_sp"], corr=group[0]["corr"],
                           reps=len(group),
                           p_human_miss_given_jev_miss_mean=float(conditional.mean()) if conditional.size else "",
                           p_human_miss_given_jev_miss_median=float(np.median(conditional)) if conditional.size else "",
                           phi_mean=float(phi.mean()) if phi.size else "",
                           phi_median=float(np.median(phi)) if phi.size else "",
                           h1_sens_final_mean=float(sens.mean()) if sens.size else ""))
    return result


P1B_SUMMARY_COLUMNS = ["config", "h_se", "h_sp", "corr", "reps", "p_human_miss_given_jev_miss_mean",
                       "p_human_miss_given_jev_miss_median", "phi_mean", "phi_median", "h1_sens_final_mean"]


def p1e_summary(analytic_rows, grid_summary):
    simulated = {(float(r["h_se"]), r["procedure"]): r for r in grid_summary
                 if r["corr"] == "none" and float(r["h_sp"]) == PRIMARY_H_SP and r["level"] == "report"}
    result = []
    for row in analytic_rows:
        sim = simulated.get((float(row["h_se"]), "human_llm_union"))
        result.append(dict(h_se=row["h_se"], reviews=row["reviews"],
                           analytic_pass_prob=row["analytic_pass_prob"],
                           analytic_expected_fails=row["analytic_expected_fails"],
                           simulated_pass_prob=sim["pass_prob"] if sim else "",
                           simulated_reps=sim["reps"] if sim else "",
                           simulated_fails_mean_median=sim["fails_median"] if sim else ""))
    return result


P1E_SUMMARY_COLUMNS = ["h_se", "reviews", "analytic_pass_prob", "analytic_expected_fails",
                       "simulated_pass_prob", "simulated_reps", "simulated_fails_mean_median"]


def p1f_summary(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["config"], row["procedure"]), []).append(row)
    result = []
    for (config, procedure), group in groups.items():
        r = sum(int(g["r_final"]) for g in group)
        tp = sum(int(g["tp_final"]) for g in group)
        effort = [float(g["effort_one_human"]) for g in group]
        result.append(dict(config=config, procedure=procedure, reviews=len(group),
                           fails=sum(int(g["fail"]) for g in group), misses=r - tp, r_total=r,
                           pooled_sens=tp / r if r else "", effort_median=float(np.median(effort)),
                           effort_pooled=sum(int(g["unique_human"]) for g in group) /
                           (2 * sum(int(g["n"]) for g in group))))
    return result


P1F_SUMMARY_COLUMNS = ["config", "procedure", "reviews", "fails", "misses", "r_total", "pooled_sens",
                       "effort_median", "effort_pooled"]


def summarize(args):
    out = Path(args.out)
    outputs = []
    grid = []
    for name, with_diff in (("p1a", True), ("p1c", True), ("p1d", True)):
        rows = read_rows(out / f"{name}.csv")
        if rows:
            summary = group_summary(rows, with_diff)
            outputs.append((f"{name}_summary.csv", summary, SUMMARY_COLUMNS))
            if name == "p1a":
                grid = summary
    rows = read_rows(out / "p1b.csv")
    if rows:
        outputs.append(("p1b_summary.csv", p1b_summary(rows), P1B_SUMMARY_COLUMNS))
    rows = read_rows(out / "p1e.csv")
    if rows:
        outputs.append(("p1e_summary.csv", p1e_summary(rows, grid), P1E_SUMMARY_COLUMNS))
    rows = read_rows(out / "p1f.csv")
    if rows:
        outputs.append(("p1f_summary.csv", p1f_summary(rows), P1F_SUMMARY_COLUMNS))
    for name, rows, columns in outputs:
        _write(out / name, rows, columns=columns)
        if args.markdown:
            print(f"\n## {name}\n")
            _print_table(rows, columns)
    print(f"summarize: {len(outputs)} tables written", flush=True)


def write_manifest(out, inputs, args, grids):
    """Record input hashes, code revision and settings; refuse to mix runs of different inputs."""
    path = Path(out) / "manifest.json"
    hashes = {name: _hash(p) for name, p in inputs.items()}
    manifest = dict(analysis=f"post hoc: added after the external-validation results were seen ({PLAN} P1)",
                    input_sha256=hashes, git_revision=git_revision(), master_seed=args.master_seed,
                    threshold=args.threshold, reps=getattr(args, "reps", None), reviews_limit=args.reviews, grids={})
    if path.is_file():
        old = json.loads(path.read_text(encoding="utf-8"))
        for name in set(old["input_sha256"]) & set(hashes):
            if old["input_sha256"][name] != hashes[name]:
                raise ValueError(f"input changed since the output folder was started: {name}")
        if (old["master_seed"], old["threshold"], old["reviews_limit"]) != (
                args.master_seed, args.threshold, args.reviews):
            raise ValueError("seed, threshold or review limit differ from the output folder's manifest")
        manifest["input_sha256"] = {**old["input_sha256"], **hashes}
        manifest["grids"] = old["grids"]
        for analysis, grid in grids.items():
            seen = old["grids"].get(analysis)
            if seen is not None and (seen["reps"] != grid["reps"] or seen["configs"] != grid["configs"]):
                raise ValueError(f"{analysis} was started in this output folder with different reps or configs")
        manifest["git_revisions_seen"] = sorted(set(old.get("git_revisions_seen", [old["git_revision"]])) |
                                                {manifest["git_revision"]})
    manifest["grids"].update(grids)
    Path(out).mkdir(parents=True, exist_ok=True)
    _json(path, manifest)


def context_arguments(args, mapping_args=None, extra=None):
    return dict(scores_a=args.scores_a, review_list=args.review_list, threshold=args.threshold,
                master_seed=args.master_seed, reviews=args.reviews, mapping_args=mapping_args, extra=extra)


def parse_list(text, cast):
    return tuple(cast(v) for v in text.split(",") if v)


def run_simulated(args, analysis, configs, inputs, mapping_args=None):
    write_manifest(args.out, inputs, args, {analysis: dict(configs=[c["id"] for c in configs], reps=args.reps)})
    tasks = [(analysis, rep, config, None) for rep in range(args.reps) for config in configs]
    return execute(analysis, tasks, args.out, context_arguments(args, mapping_args), args.workers, args.time_only)


def command_p1a(args):
    configs = grid_configs(parse_list(args.h_se, float), parse_list(args.h_sp, float), parse_list(args.corr, str))
    return run_simulated(args, "p1a", configs, dict(scores_a=args.scores_a, review_list=args.review_list))


def command_p1c(args):
    configs = share_configs(parse_list(args.corr, str), parse_list(args.modes, str))
    inputs = dict(scores_a=args.scores_a, review_list=args.review_list,
                  dataset=Path(args.dataset) / "dataset.json")
    return run_simulated(args, "p1c", configs, inputs, dict(dataset=args.dataset, bench_root=args.bench_root))


def command_p1d(args):
    configs = hetero_configs(parse_list(args.corr, str), parse_list(args.sd, float))
    return run_simulated(args, "p1d", configs, dict(scores_a=args.scores_a, review_list=args.review_list))


def command_p1e(args):
    ctx = Context(args.scores_a, args.review_list, args.threshold, args.master_seed, args.reviews)
    write_manifest(args.out, dict(scores_a=args.scores_a, review_list=args.review_list), args,
                   dict(p1e=dict(configs=list(parse_list(args.h_se, float)), reps=None)))
    run_analytic(ctx, args.out, parse_list(args.h_se, float))
    print("p1e: analytic pass probabilities written", flush=True)


def command_p1f(args):
    ctx = Context(args.scores_a, args.review_list, args.threshold, args.master_seed, args.reviews)
    batch, read_n, stored = strategy_inputs(args.runs_independent, args.readdepth, ctx.reviews)
    extra = dict(calib_batch=batch, read_n=read_n, stored=stored)
    configs = strategy_configs(parse_list(args.corr, str))
    inputs = dict(scores_a=args.scores_a, review_list=args.review_list, readdepth=args.readdepth,
                  runs_independent=Path(args.runs_independent) / "runs.csv")
    write_manifest(args.out, inputs, args, {"p1f": dict(configs=[c["id"] for c in configs], reps=None)})
    tasks = [("p1f", 0, config, review) for config in configs for review in ctx.reviews]
    return execute("p1f", tasks, args.out, context_arguments(args, extra=extra), args.workers, args.time_only)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def common(p, reps=True):
        p.add_argument("--scores-a", required=True)
        p.add_argument("--review-list", required=True)
        p.add_argument("--out", required=True)
        p.add_argument("--threshold", type=float, default=THRESHOLD)
        p.add_argument("--master-seed", type=int, default=MASTER_SEED)
        p.add_argument("--reviews", type=int, default=None, help="use only the first N reviews (testing)")
        p.add_argument("--workers", type=int, default=1)
        p.add_argument("--time-only", action="store_true",
                       help="run one unit, print its wall time, write nothing")
        if reps:
            p.add_argument("--reps", type=int, default=REPS)

    a = commands.add_parser("p1a")
    common(a)
    a.add_argument("--h-se", default=",".join(str(v) for v in H_SE))
    a.add_argument("--h-sp", default=",".join(str(v) for v in H_SP))
    a.add_argument("--corr", default=",".join(CORRELATIONS))
    c = commands.add_parser("p1c")
    common(c)
    c.add_argument("--dataset", required=True)
    c.add_argument("--bench-root", required=True)
    c.add_argument("--corr", default=",".join(P1C_CORRELATIONS))
    c.add_argument("--modes", default=",".join(SHARE_MODES))
    d = commands.add_parser("p1d")
    common(d)
    d.add_argument("--corr", default=",".join(P1C_CORRELATIONS))
    d.add_argument("--sd", default=",".join(str(v) for v in HETERO_SD))
    e = commands.add_parser("p1e")
    common(e, reps=False)
    e.add_argument("--h-se", default=",".join(str(v) for v in H_SE))
    f = commands.add_parser("p1f")
    common(f, reps=False)
    f.add_argument("--runs-independent", required=True)
    f.add_argument("--readdepth", required=True)
    f.add_argument("--corr", default=",".join(P1F_CORRELATIONS))
    s = commands.add_parser("summarize")
    s.add_argument("--out", required=True)
    s.add_argument("--markdown", action="store_true")
    args = parser.parse_args(argv)
    if args.command != "summarize" and not 0 <= args.threshold <= 1:
        raise ValueError("threshold must lie in [0, 1]")
    {"p1a": command_p1a, "p1c": command_p1c, "p1d": command_p1d, "p1e": command_p1e,
     "p1f": command_p1f, "summarize": summarize}[args.command](args)


if __name__ == "__main__":
    main()
