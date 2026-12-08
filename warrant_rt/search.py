"""Scenario search arms. Each arm proposes scenarios (u, task, init) in batches and learns from outcomes.

A scenario's score is graded so search can climb toward failure: successes score below 0.5 (slower = higher),
failures score 0.5-1.0 (less progress = higher).

  random     uniform in the cube; each trigger group left at nominal with probability p_nominal_group
  cem        cross-entropy method over the cube (per-task-agnostic), elites by score
  surrogate  Warrant guided search: boosted-tree classifier of failure on (u, task); proposals from a mixture of
             uniform samples and mutations of known failures; batch chosen by predicted failure probability with
             at most `per_cell` proposals per cell (cell = active trigger groups x most-deviated parameter), so the
             batch spreads across kinds of failure instead of piling onto one
Python 3.8 compatible.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .space import ScenarioSpace
from .trace import Trace
from .framework import TH


def score(tr: Trace) -> float:
    if tr.success:
        return 0.5 * tr.steps / max(1, tr.max_steps)
    d = np.linalg.norm(tr.eef[:tr.steps] - tr.target[:tr.steps], axis=1)
    reached = float(d.min() < TH["reach"])
    lifted = float(np.max(tr.target[:tr.steps, 2] - tr.target[0, 2]) > TH["lift"])
    return 1.0 - 0.25 * reached - 0.25 * lifted


def cell_key(space: ScenarioSpace, u: np.ndarray) -> Tuple:
    act = tuple(space.active_groups(u))
    dev = np.abs(np.asarray(u) - space.u_nominal())
    return act + (space.names[int(np.argmax(dev))],)


class Arm:
    name = "arm"

    def __init__(self, space: ScenarioSpace, n_tasks: int, n_init: int, rng: np.random.Generator,
                 p_nominal_group: float = 0.5, init_range: Optional[Tuple[int, int]] = None):
        self.space, self.n_tasks, self.n_init, self.rng = space, n_tasks, n_init, rng
        self.init_lo, self.init_hi = init_range if init_range else (0, n_init)      # [lo, hi)
        self.p0 = p_nominal_group
        self.U: List[np.ndarray] = []; self.task: List[int] = []; self.init: List[int] = []; self.y: List[float] = []
        self.fail: List[bool] = []

    def _base(self, n):
        return self.rng.integers(0, self.n_tasks, n), self.rng.integers(self.init_lo, self.init_hi, n)

    def propose(self, n: int):
        raise NotImplementedError

    def observe(self, U, tasks, inits, traces: Sequence[Trace]):
        for u, t, i, tr in zip(U, tasks, inits, traces):
            self.U.append(np.asarray(u)); self.task.append(int(t)); self.init.append(int(i))
            self.y.append(score(tr)); self.fail.append(not tr.success)


class RandomArm(Arm):
    name = "random"

    def propose(self, n):
        t, i = self._base(n)
        return self.space.sample(self.rng, n, self.p0), t, i


class CEMArm(Arm):
    name = "cem"

    def __init__(self, *a, elite_frac=0.2, warm=0.25, **k):
        super().__init__(*a, **k)
        self.mu = None; self.sd = None; self.elite_frac = elite_frac; self.warm = warm

    def propose(self, n):
        t, i = self._base(n)
        if len(self.y) < 20:
            return self.space.sample(self.rng, n, self.p0), t, i
        Y = np.array(self.y); U = np.array(self.U)
        k = max(5, int(self.elite_frac * len(Y)))
        e = U[np.argsort(-Y)[:k]]
        mu, sd = e.mean(0), np.maximum(e.std(0), 0.05)
        X = np.clip(mu + sd * self.rng.standard_normal((n, self.space.dim)), 0, 1)
        nw = int(self.warm * n)
        if nw:
            X[:nw] = self.space.sample(self.rng, nw, self.p0)
        return X, t, i


class SurrogateArm(Arm):
    name = "surrogate"

    def __init__(self, *a, n_init_random=0.25, pool=4000, per_cell=2, explore=0.15, **k):
        super().__init__(*a, **k)
        self.n_init_random, self.pool, self.per_cell, self.explore = n_init_random, pool, per_cell, explore
        self.budget_hint = None

    def _features(self, U, tasks):
        oh = np.zeros((len(U), self.n_tasks)); oh[np.arange(len(U)), np.asarray(tasks)] = 1.0
        return np.hstack([np.asarray(U), oh])

    def propose(self, n):
        t, i = self._base(n)
        n0 = int(self.n_init_random * (self.budget_hint or 400))
        F = np.array(self.fail)
        if len(self.y) < max(n0, 20) or F.sum() < 3 or F.all():
            return self.space.sample(self.rng, n, self.p0), t, i
        from sklearn.ensemble import HistGradientBoostingClassifier
        U = np.array(self.U); T = np.array(self.task)
        clf = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.08, random_state=int(self.rng.integers(1e9)))
        clf.fit(self._features(U, T), F.astype(int))
        # candidate pool: uniform + mutations of found failures
        nu = self.pool // 2
        Cu = self.space.sample(self.rng, nu, self.p0)
        fidx = np.flatnonzero(F)
        pick = self.rng.choice(fidx, self.pool - nu)
        Cm = np.clip(U[pick] + 0.12 * self.rng.standard_normal((len(pick), self.space.dim)), 0, 1)
        # mutations also randomly reset whole groups to nominal (pushes toward minimal triggers)
        for g in self.space.groups:
            idx = self.space.group_index(g)
            r = self.rng.random(len(Cm)) < 0.2
            Cm[np.ix_(r, idx)] = self.space.u_nominal()[idx]
        C = np.vstack([Cu, Cm])
        Ct = np.r_[self.rng.integers(0, self.n_tasks, nu), T[pick]]
        Ci = np.r_[self.rng.integers(self.init_lo, self.init_hi, nu), np.array(self.init)[pick]]
        p = clf.predict_proba(self._features(C, Ct))[:, 1]
        order = np.argsort(-p)
        n_exp = int(self.explore * n)
        chosen, count = [], {}
        for j in order:
            key = cell_key(self.space, C[j])
            if count.get(key, 0) >= self.per_cell:
                continue
            chosen.append(j); count[key] = count.get(key, 0) + 1
            if len(chosen) >= n - n_exp:
                break
        X = C[chosen]; tt = Ct[chosen]; ii = Ci[chosen]
        if n_exp or len(X) < n:
            m = n - len(X)
            X = np.vstack([X, self.space.sample(self.rng, m, self.p0)])
            tt = np.r_[tt, t[:m]]; ii = np.r_[ii, i[:m]]
        return X, tt, ii


ARMS = dict(random=RandomArm, cem=CEMArm, surrogate=SurrogateArm)
