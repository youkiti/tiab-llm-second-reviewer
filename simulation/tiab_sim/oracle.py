"""Event-log reference-label access under PROTOCOL.md 14.1."""

from collections.abc import Callable

import numpy as np


def _record_ids(ids, n: int) -> np.ndarray:
    """Copy and validate a one-dimensional sequence of record indices."""
    values = np.asarray(ids)
    if values.ndim != 1 or (values.size and values.dtype.kind not in "iu"):
        raise ValueError("ids must be a one-dimensional integer sequence")
    if np.any(values < 0) or np.any(values >= n):
        raise ValueError("record id out of range")
    return values.astype(np.intp, copy=True)


class LabelView:
    """Strategy-facing access through reveal only (PROTOCOL.md 14.1).

    The lookup closure holds reference labels; no label array or Oracle is
    stored as a view attribute. This is an API boundary, not a Python sandbox.
    """

    def __init__(self, n: int, lookup: Callable[[np.ndarray], np.ndarray]) -> None:
        self.n = n
        self._lookup = lookup
        self._revealed = np.zeros(n, dtype=bool)
        self._positives = np.zeros(n, dtype=bool)
        self._n_revealed = 0
        self._positives_found = 0
        self._events: list[tuple[str, np.ndarray]] = []

    def reveal(self, ids, tag: str = "check") -> np.ndarray:
        """Return labels in input order and log even repeated checks."""
        ids = _record_ids(ids, self.n)
        labels = self._lookup(ids)
        unique = np.unique(ids)
        self._n_revealed += int((~self._revealed[unique]).sum())
        positive = np.unique(ids[labels])
        self._positives_found += int((~self._positives[positive]).sum())
        self._revealed[ids] = True
        self._positives[ids[labels]] = True
        self._events.append((tag, ids.copy()))
        return labels.copy()

    @property
    def revealed_mask(self) -> np.ndarray:
        return self._revealed.copy()

    @property
    def n_revealed(self) -> int:
        return self._n_revealed

    @property
    def positives_found(self) -> int:
        return self._positives_found

    @property
    def events(self) -> list[tuple[str, np.ndarray]]:
        return [(tag, ids.copy()) for tag, ids in self._events]


class Oracle:
    """Runner-held labels and evaluation under PROTOCOL.md 14.1."""

    def __init__(self, labels: np.ndarray, final: np.ndarray | None = None) -> None:
        self.__labels = np.array(labels, dtype=bool, copy=True)
        if self.__labels.ndim != 1 or not self.__labels.size:
            raise ValueError("labels must be a nonempty one-dimensional array")

        self.__final = np.array(labels if final is None else final, dtype=bool, copy=True)
        if (self.__final.shape != self.__labels.shape or
                np.any(self.__final & ~self.__labels)):
            raise ValueError("final must be a subset of labels")

    def view(self) -> LabelView:
        """Create independent revealed state with a label lookup closure."""
        labels = self.__labels

        def lookup(ids: np.ndarray) -> np.ndarray:
            return labels[ids].copy()

        return LabelView(len(labels), lookup)

    def evaluate(self, view: LabelView) -> dict:
        """Score screening and final inclusion outcomes (PROTOCOL.md 7, 12.1)."""
        r = int(self.__labels.sum())
        tp = int(self.__labels[view.revealed_mask].sum())
        r_final = int(self.__final.sum())
        tp_final = int(self.__final[view.revealed_mask].sum())
        return {
            "r_final": r_final, "tp_final": tp_final,
            "sensitivity_final": tp_final / r_final if r_final else float("nan"),
            "advanced": tp,
            "r": r, "tp": tp, "fn": r - tp,
            "sensitivity": tp / r if r else float("nan"),
            "unique_human": view.n_revealed,
            "workload_fraction": view.n_revealed / len(self.__labels),
        }
