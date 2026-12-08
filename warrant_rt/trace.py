"""Common episode trace. Every environment adapter (LIBERO, the CPU stand-in, a real robot) fills the same fields,
so tagging, clustering and reporting never depend on the simulator.

Units: metres, seconds of simulated time via `dt`. Arrays are per control step after the settling wait.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np


@dataclass
class Trace:
    success: bool
    steps: int
    max_steps: int
    dt: float
    eef: np.ndarray                    # (T, 3) end-effector position
    grip: np.ndarray                   # (T,) gripper opening, larger = more open (any monotone measure)
    action: np.ndarray                 # (T, A) commands the policy issued (before injected noise, scale or delay)
    target: np.ndarray                 # (T, 3) position of the object the task is about
    others: Dict[str, np.ndarray] = field(default_factory=dict)   # name -> (T, 3) other movable objects
    table_z: float = 0.0
    events: List[Dict] = field(default_factory=list)              # e.g. {"t": 80, "kind": "interaction", ...}
    contact: Optional[np.ndarray] = None                           # (T,) gripper touching the target, if known
    info: Dict = field(default_factory=dict)                      # adapter-specific (video path, seed, gt labels)

    def to_npz_dict(self) -> Dict:
        d = dict(success=self.success, steps=self.steps, max_steps=self.max_steps, dt=self.dt, eef=self.eef,
                 grip=self.grip, action=self.action, target=self.target, table_z=self.table_z)
        for k, v in self.others.items():
            d["other__" + k] = v
        return d
