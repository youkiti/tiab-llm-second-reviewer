"""Event-log and label-boundary checks for PROTOCOL.md 14.1."""

import math

import numpy as np
import pytest

from tiab_sim.oracle import Oracle


def test_reveal_order_idempotence_and_copies():
    labels = np.array([True, False, True, False])
    view = Oracle(labels).view()
    ids = np.array([2, 1, 2])
    result = view.reveal(ids)
    np.testing.assert_array_equal(result, labels[ids])
    assert view.n_revealed == 2
    view.reveal(ids)
    assert view.n_revealed == 2
    assert len(view.events) == 2
    assert view.positives_found == labels[view.revealed_mask].sum() == 1
    ids[:] = 0
    result[:] = False
    mask = view.revealed_mask
    mask[:] = False
    events = view.events
    events[0][1][:] = 0
    events.clear()
    np.testing.assert_array_equal(view.events[0][1], [2, 1, 2])
    assert view.n_revealed == 2
    assert view.positives_found == 1


def test_evaluation():
    oracle = Oracle(np.array([True, False, True, False]))
    view = oracle.view()
    view.reveal([0, 1])
    assert oracle.evaluate(view) == dict(r=2, tp=1, fn=1, sensitivity=0.5,
                                         unique_human=2, workload_fraction=0.5,
                                         r_final=2, tp_final=1, sensitivity_final=0.5, advanced=1)
    empty = Oracle(np.zeros(4, dtype=bool))
    assert math.isnan(empty.evaluate(empty.view())["sensitivity"])


def test_label_boundary_and_independent_views():
    labels = np.array([True, False, True, False])
    oracle = Oracle(labels)
    first, second = oracle.view(), oracle.view()
    for view in (first, second):
        assert not any(isinstance(value, np.ndarray) and np.array_equal(value, labels)
                       for value in vars(view).values())
        assert not any(isinstance(value, Oracle) for value in vars(view).values())
        assert not hasattr(view, "labels") and not hasattr(view, "_labels")
    labels[:] = False
    assert first.reveal([0])[0]
    assert first.n_revealed == 1
    assert second.n_revealed == 0


@pytest.mark.parametrize("ids", [[-1], [4], [0.5], [[0]]])
def test_invalid_ids_do_not_change_state(ids):
    view = Oracle(np.zeros(4, dtype=bool)).view()
    with pytest.raises(ValueError):
        view.reveal(ids)
    assert view.n_revealed == 0
    assert view.events == []
