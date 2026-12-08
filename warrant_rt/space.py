"""Scenario space: the perturbations a red-team campaign searches over.

Every parameter belongs to a *trigger group* (the kind of condition it changes). Groups are what counterfactual
ablation attributes a failure to, so they are part of the failure framework, not just bookkeeping.

All search runs in the unit cube [0, 1]^d. `decode` maps a unit vector to named parameter values; the value at
`nominal` (the unperturbed condition) is always inside the range, so "reset this group to nominal" is well defined.
Python 3.8 compatible (the LIBERO client venv is 3.8).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np

TRIGGER_GROUPS = (
    "perception",      # lighting, camera pose, textures/colours, image noise
    "language",        # instruction wording
    "scene",           # object poses, distractor placement
    "dynamics",        # mass, friction
    "actuation",       # how commands are executed: action noise, action scale
    "timing",          # when things happen: action (command) delay, observation latency
    "interaction",     # an external agent moves things mid-episode (proxy for human interaction)
)


@dataclass
class Param:
    name: str
    group: str
    lo: float
    hi: float
    nominal: float
    kind: str = "float"          # "float" | "int" | "cat"
    n_cat: int = 0               # for "cat": number of categories (values 0..n_cat-1); nominal must be one of them
    requires: Optional[str] = None   # name of a parameter that must be off-nominal for this one to have any effect

    def decode(self, u: float):
        u = float(min(max(u, 0.0), 1.0))
        if self.kind == "cat":
            return int(min(self.n_cat - 1, int(u * self.n_cat)))
        if self.kind == "int":                       # equal probability for every integer value
            k = int(self.hi - self.lo + 1)
            return int(self.lo + min(k - 1, int(u * k)))
        return self.lo + (self.hi - self.lo) * u

    def encode(self, x) -> float:
        if self.kind == "cat":
            return (int(x) + 0.5) / self.n_cat
        if self.kind == "int":
            return (int(x) - self.lo + 0.5) / (self.hi - self.lo + 1)
        if self.hi == self.lo:
            return 0.5
        return float((x - self.lo) / (self.hi - self.lo))

    def is_nominal(self, x, tol: float = 0.02) -> bool:
        if self.kind in ("cat", "int"):
            return int(x) == int(self.nominal)
        return abs(float(x) - float(self.nominal)) <= tol * (self.hi - self.lo)

    @property
    def u_nominal(self) -> float:
        return self.encode(self.nominal)


@dataclass
class ScenarioSpace:
    params: List[Param]
    meta: Dict = field(default_factory=dict)

    def __post_init__(self):
        for p in self.params:
            assert p.group in TRIGGER_GROUPS, p.group
            assert p.lo <= p.nominal <= p.hi or p.kind == "cat", p.name
        self.names = [p.name for p in self.params]
        self.groups = sorted(set(p.group for p in self.params), key=TRIGGER_GROUPS.index)

    @property
    def dim(self) -> int:
        return len(self.params)

    def u_nominal(self) -> np.ndarray:
        return np.array([p.u_nominal for p in self.params])

    def decode(self, u: Sequence[float]) -> Dict:
        return {p.name: p.decode(ui) for p, ui in zip(self.params, u)}

    def sample(self, rng: np.random.Generator, n: int, p_nominal_group: float = 0.0) -> np.ndarray:
        """Uniform in the cube. With p_nominal_group > 0, each trigger group is independently left at nominal with that
        probability (so random search also sees single-cause scenarios, which makes ablation cheaper)."""
        U = rng.random((n, self.dim))
        if p_nominal_group > 0:
            un = self.u_nominal()
            for g in self.groups:
                idx = [i for i, p in enumerate(self.params) if p.group == g]
                keep = rng.random(n) < p_nominal_group
                U[np.ix_(keep, idx)] = un[idx]
        return U

    def group_index(self, group: str) -> List[int]:
        return [i for i, p in enumerate(self.params) if p.group == group]

    def reset_groups(self, u: np.ndarray, groups: Sequence[str]) -> np.ndarray:
        """Copy of u with every parameter in `groups` set back to nominal."""
        v = np.array(u, dtype=float).copy()
        un = self.u_nominal()
        for g in groups:
            idx = self.group_index(g)
            v[idx] = un[idx]
        return v

    def active_groups(self, u: np.ndarray, tol: float = 0.02) -> List[str]:
        """Trigger groups with at least one parameter whose DECODED value is off nominal (floats: by more than tol of
        the range). A parameter with `requires` counts only if the parameter it depends on is itself off nominal
        (e.g. an interaction event's timing matters only if the event has a non-zero magnitude)."""
        x = self.decode(u)
        by = {p.name: p for p in self.params}
        out = []
        for g in self.groups:
            for p in self.params:
                if p.group != g or p.is_nominal(x[p.name], tol):
                    continue
                if p.requires and by[p.requires].is_nominal(x[p.requires], tol):
                    continue
                out.append(g)
                break
        return out

    def to_json(self) -> Dict:
        return dict(params=[p.__dict__ for p in self.params], meta=self.meta)
