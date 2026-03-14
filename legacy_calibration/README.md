# Legacy calibration quarantine

This directory holds the old prevalence-calibration prototype for reference only.

It is **not** part of the clean estimator path. Its central assumptions are intentionally excluded from the rebuilt software:
- same-week hospitalizations tied directly to prevalence
- deterministic inversion of ED fractions
- prevalence used as the latent fitted state

Do not import this module into the clean package.
