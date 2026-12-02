"""Modèle FinOps / Green IT — HYPOTHÈSES illustratives (prix et intensités carbone indicatifs, à recalibrer
avec la facture cloud réelle et les facteurs du fournisseur). Compare architecture « naïve » vs « optimisée »."""
import json
SC = [1_000, 10_000, 100_000, 1_000_000]
# hypothèses
REQ_PER_USER_DAY, PEAK_FACTOR, REQ_PER_VCPU_S = 25, 6, 120
VCPU_H, VCPU_H_OPT = 0.040, 0.040 * 0.45          # à la demande vs (spot/savings plan + ARM)
STORAGE_GB_PER_USER, STO_HOT, STO_COOL = 0.05, 0.023, 0.004
IMG_PER_USER_MONTH, GPU_S_PER_IMG, GPU_H = 0.15, 6, 1.2
KWH_PER_VCPU_H, PUE, GCO2_KWH, GCO2_KWH_GREEN = 0.0075, 1.2, 380, 80
rows = []
for u in SC:
    avg_rps = u * REQ_PER_USER_DAY / 86400
    peak_rps = avg_rps * PEAK_FACTOR
    # naïf : dimensionné pour le pic 24/7, sans cache, stockage chaud, GPU dédié 24/7
    vcpu_naive = max(2, peak_rps / REQ_PER_VCPU_S * 1.5)
    compute_naive = vcpu_naive * 730 * VCPU_H
    storage_naive = u * STORAGE_GB_PER_USER * 12 * STO_HOT
    gpu_naive = max(1, u * IMG_PER_USER_MONTH * GPU_S_PER_IMG / 3600 / 730 * 4) * 730 * GPU_H
    # optimisé : autoscaling (moyenne+marge), cache 70 % de hits, froid 80 %, serverless GPU à l'usage, spot/ARM
    vcpu_opt = max(2, (avg_rps * 2.0) * 0.3 / REQ_PER_VCPU_S + peak_rps * 0.3 / REQ_PER_VCPU_S * 0.3)
    compute_opt = vcpu_opt * 730 * VCPU_H_OPT * 1.15
    storage_opt = u * STORAGE_GB_PER_USER * 12 * (0.2 * STO_HOT + 0.8 * STO_COOL)
    gpu_opt = u * IMG_PER_USER_MONTH * GPU_S_PER_IMG / 3600 * GPU_H * 1.3
    kwh_n = (vcpu_naive * 730 * KWH_PER_VCPU_H + gpu_naive / GPU_H * 0.3 * 730 / 730) * PUE
    kwh_o = (vcpu_opt * 730 * KWH_PER_VCPU_H + gpu_opt / GPU_H * 0.3) * PUE
    rows.append({"users": u, "peak_rps": round(peak_rps, 1),
        "naive_usd_month": round(compute_naive + storage_naive + gpu_naive), "optim_usd_month": round(compute_opt + storage_opt + gpu_opt),
        "naive_kgco2e_month": round(kwh_n * GCO2_KWH / 1000, 1), "optim_kgco2e_month": round(kwh_o * GCO2_KWH_GREEN / 1000, 1)})
for r in rows:
    r["cost_saving_pct"] = round(100 * (1 - r["optim_usd_month"] / r["naive_usd_month"]))
    r["co2_saving_pct"] = round(100 * (1 - r["optim_kgco2e_month"] / r["naive_kgco2e_month"]))
    r["optim_usd_per_user"] = round(r["optim_usd_month"] / r["users"], 4)
json.dump(rows, open("docs/data/finops.json", "w"), indent=2); 
for r in rows: print(r)
