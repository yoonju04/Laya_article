# Laya v17 B1 static Q2 rule (Stateflow conditions that change X)

Protocol: `research/laya_v17_B1_static_rule.md`. Model: `experiments/models/Autotrans_shift.mdl` (sha256 `94ad48ea7372676a1c558ded9da3c3be83ee6de58df44c5237c2ac6628740b0d`).
MATLAB-free `.mdl` parse; no simulation and no GPU. All twelve rows are **4절 사양**.

Native pick (named specs): **speed**. Counts: speed=2. Unmapped identifiers (not counted): {'down_th': 1, 'up_th': 1}

| spec | X | static-rule pick | counts | Laya B' Q2 | human Q2 | agrees human | agrees Laya B' |
|---|---|---|---|---|---|---|---|
| AT51 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT51_ren | sig05 | sig03 | sig03=2 | sig02 | sig03 | yes | no |
| AT54 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT54_ren | sig05 | sig03 | sig03=2 | sig02 | sig03 | yes | no |
| AT51_d2p0 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT51_d2p0_ren | sig05 | sig03 | sig03=2 | sig02 | sig03 | yes | no |
| AT51_d3p0 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT51_d3p0_ren | sig05 | sig03 | sig03=2 | sig02 | sig03 | yes | no |
| AT54_d2p0 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT54_d2p0_ren | sig05 | sig03 | sig03=2 | — | sig03 | yes | — |
| AT54_d3p0 | gear | speed | speed=2 | speed | speed | yes | yes |
| AT54_d3p0_ren | sig05 | sig03 | sig03=2 | — | sig03 | yes | — |

Qualifying transitions (native names; same set for every named item):

- `second → third` cond=`∅` action=`∅` trigger=`UP` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `first → second` cond=`∅` action=`∅` trigger=`UP` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `third → fourth` cond=`∅` action=`∅` trigger=`UP` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `second → first` cond=`∅` action=`∅` trigger=`DOWN` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `fourth → third` cond=`∅` action=`∅` trigger=`DOWN` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `third → second` cond=`∅` action=`∅` trigger=`DOWN` reasons=['dest_state_assigns_X']; mapped=— unmapped=—
- `downshifting → steady_state` cond=`speed <= down_th` action=`gear_state.DOWN` trigger=`after(TWAIT,tick)` reasons=['event_broadcast_to_changing_transition:DOWN']; mapped=['speed'] unmapped=['down_th']
- `upshifting → steady_state` cond=`speed >= up_th` action=`gear_state.UP` trigger=`after(TWAIT,tick)` reasons=['event_broadcast_to_changing_transition:UP']; mapped=['speed'] unmapped=['up_th']
