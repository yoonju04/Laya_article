# ARCH Simulink models (not in this repository)

The ARCH-COMP Automatic Transmission and Chasing Cars models are third-party
files and are gitignored, as in the source tree.

Place these files here before running the MATLAB harness:

- `Autotrans_shift.mdl`
- `sldemo_autotrans_data.mat` (imperial units; sha256 starts with `a6bc4b03`)
- `cars.mdl`

They are the same copies used by Ψ-TaLiRo and LLM-Falsifier. The Python
harness is `experiments/sf/arch.py` plus `experiments/matlab/arch_sim_i1.m`.

Do not run the confirmation specifications AT6a or AT6abc.
