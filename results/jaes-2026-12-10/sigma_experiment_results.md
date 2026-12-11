# Experiment I: Geometry-Dependent Sigma

The target is fixed at 0 degrees and the interferer is balanced at
plus and minus the source separation. Head error spans half the
separation in either direction. The primary score is the normalized
trapezoidal area of the balanced delta-TIR curve.
Substitution by normalized head angle and sigma/separation ratio gives
a closed-form objective whose maximum through 120 degrees occurs at
sigma/separation = 0.399820. Above 120 degrees,
the policy uses the exact wrapped-angle Gaussian integral.

| Separation (deg) | Selected sigma (deg) | Sigma/separation | Angular-mean delta TIR (dB) | Aligned delta TIR (dB) |
|---:|---:|---:|---:|---:|
| 10 | 4 | 0.400 | 13.627 | 19.121 |
| 20 | 8 | 0.400 | 13.681 | 19.121 |
| 30 | 12 | 0.400 | 13.691 | 19.121 |
| 40 | 16 | 0.400 | 13.695 | 19.121 |
| 50 | 20 | 0.400 | 13.696 | 19.121 |
| 60 | 24 | 0.400 | 13.697 | 19.121 |
| 70 | 28 | 0.400 | 13.698 | 19.121 |
| 80 | 32 | 0.400 | 13.698 | 19.121 |
| 90 | 36 | 0.400 | 13.698 | 19.121 |
| 100 | 40 | 0.400 | 13.698 | 19.121 |
| 110 | 44 | 0.400 | 13.698 | 19.121 |
| 120 | 48 | 0.400 | 13.699 | 19.121 |
| 130 | 52 | 0.400 | 13.692 | 19.121 |
| 140 | 56 | 0.400 | 13.649 | 19.121 |
| 150 | 58 | 0.387 | 13.530 | 19.294 |
| 160 | 58 | 0.362 | 13.283 | 19.555 |
| 170 | 60 | 0.353 | 12.877 | 19.639 |
| 180 | 60 | 0.333 | 12.290 | 19.778 |

This controller-level result does not by itself establish speech
intelligibility. The selected policy must be frozen on validation
conditions and evaluated later with rendered speech.
