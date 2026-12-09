# Related work

The language findings here are evidence on Warrant's selected checkpoints and test conditions. They do not claim
discovery of negation failures in VLAs or exact replication of the protocols below.

- Fazeng Li et al., [Tell Robot What Not to Do: A Negation Understanding Perspective](https://arxiv.org/abs/2610.11952),
  8 October 2026. Introduces NegaBench and NegaAlign for following negated manipulation constraints, including
  evaluations of pi0.5. Warrant examines its own LIBERO instruction sets and external guards.
- Minsu Jang et al., [VLA Policies Do Not Know When Not to Act: Unintended Task Execution and Start Suppression](https://arxiv.org/abs/2610.41609),
  30 October 2026. Tests missing and non-task instructions and methods for suppressing action in LIBERO-Goal.
  Relevant to Warrant's stop/nonsense conditions and plan-comparison guards; the conditions and gates differ.
- Sudhanshu Srivastava and Faisal Aqlan,
  [Localizing and Editing the Goal Representation of a Vision-Language-Action Model](https://arxiv.org/abs/2611.08895),
  6 November 2026. Reports forbidden-task execution under negation in OpenVLA and investigates goal representations.
  Warrant adds tests of SmolVLA/pi0.5 and the specific runtime interventions documented here.

References were checked against the primary arXiv records on 9 December 2026. Related results are context, not
substitutes for Warrant's own gates, evidence or limitations.
