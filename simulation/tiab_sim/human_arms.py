"""Reference arms outside PROTOCOL.md 10–11.

Each is a reference rule outside PROTOCOL.md 10.2 modelling reviewer error,
which replay of existing human judgments (PROTOCOL.md 7) does not.
dual_human differs from all_human: the latter returns the recorded consensus
by construction and therefore has sensitivity 1.
"""

HUMAN_ARMS = ("single_human", "dual_human", "human_llm_union", "human_llm_adjudicated")


def run_human_arm(arm, ds) -> dict:
    """Count person-judgments; reference rule outside PROTOCOL.md 10.2."""
    judgments = ds.n
    if arm == "single_human":
        included = ds.human1
    elif arm == "dual_human":
        included = ds.human1 | ds.human2
        judgments = 2 * ds.n
    elif arm == "human_llm_union":
        included = ds.human1 | ds.llm_positive
    elif arm == "human_llm_adjudicated":
        disputed = ds.llm_positive & ~ds.human1
        included = ds.human1 | (disputed & ds.human2)
        judgments += int(disputed.sum())
    else:
        raise ValueError(f"unknown human arm: {arm}")
    tp = int((included & ds.labels).sum())
    tp_final = int((included & ds.final).sum())
    return dict(r=ds.r, tp=tp, fn=ds.r - tp,
                sensitivity=tp / ds.r if ds.r else float("nan"),
                r_final=ds.r_final, tp_final=tp_final,
                sensitivity_final=tp_final / ds.r_final if ds.r_final else float("nan"),
                advanced=int(included.sum()), unique_human=ds.n,
                workload_fraction=judgments / (2 * ds.n), procedure=arm)
