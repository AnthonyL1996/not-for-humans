# When not to use agents

Last verified: 2026-12-26

| Rule | Basis | Does not apply when |
|---|---|---|
| Skip the loop when nothing can reject a bad result | See [stop rules](loops-and-stop-rules.md) | A person reviews every result and that is cheap |
| Skip it when success is a matter of taste | Opinion | You want options to choose from, not a finished result |
| Skip it when the task happens once and is faster by hand | Opinion | You want to learn how the agent behaves |
| Do not trust the feeling of speed; measure | Study: METR's 2025 trial, below | The work is too small for the time to matter |

In [METR's 2025 trial](https://arxiv.org/abs/2507.09089), experienced open-source developers took 19% longer with AI while believing they had been 20% faster. METR's [2026 follow-up](https://metr.org/blog/2026-02-24-uplift-update/) points toward a speedup, but the confidence intervals include zero and selection effects are large; METR thinks a speedup is likely, yet calls its data very weak evidence for the size. Measure your own cycle time and rework.
