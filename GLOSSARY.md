# P3 Microphysics

The P3 cloud microphysics scheme, together with the one-dimensional model used to exercise and check it.

## Language

**Scheme**:
The P3 parameterization itself, independent of any model that calls it.
_Avoid_: Model, P3 model

**Kinematic driver**:
The one-dimensional column model that prescribes an updraft and calls the scheme at each time step.
_Avoid_: Test program, 1D model, cloud model

**Configuration**:
A choice of ice-category count, triple-moment ice and liquid fraction, named by those three values in order: `2TT` is two categories with both options on.
_Avoid_: Case, test, setup

**Lookup table**:
A precomputed, independently versioned table of ice properties that the scheme needs before it can run.
_Avoid_: Data file, LUT

**Reference output**:
Kinematic driver output for one configuration, produced from the current sources by the original build and used to judge another build.
_Avoid_: Baseline, expected results, last-commit results
