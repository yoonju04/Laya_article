# v14 GPU scoring on PC (L0, no training): R2-short then R6, all 299 steps (seed 6-10 subset is the primary range).
# Started only after the v13 GPU work (R3 train+score, R1/R2 seed 1-5 scoring) has finished.
$root = "C:\Users\omen\sil_bench\surrogate_falsif"
$py = "$root\.venv-laya-gpu\Scripts\python.exe"
$env:HF_HUB_OFFLINE = "1"
Set-Location $root
foreach ($t in @(@("r2short", "results\laya_v14\r2short_inputs_L5.json"), @("r6", "results\laya_v14\r6_inputs_L5.json"))) {
  $tag = $t[0]; $inp = $t[1]
  $out = "results\laya_v14\$($tag)_scores_all.json"
  if (Test-Path $out) { continue }
  & $py -u experiments\laya_v13\pc_stage1_score.py $inp $out --seed-min 1 --seed-max 10 --tag $tag 1> "results\laya_v14\$($tag)_all.out" 2> "results\laya_v14\$($tag)_all.err"
}
"ALL_DONE $(Get-Date -Format o)" | Out-File -Encoding ascii "results\laya_v14\gpu_done.txt"
