import json, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
B="#0b6e99"; R="#c0392b"; G="#1b8a5a"; O="#c27c0e"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
e = json.load(open("docs/data/sim_eda.json"))
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
m = ["p50_ms", "p95_ms", "p99_ms"]; x = range(3)
ax[0].bar([i-.2 for i in x], [e["sync"][k] for k in m], .4, color=R, label="REST synchrone"); ax[0].bar([i+.2 for i in x], [e["async"][k] for k in m], .4, color=G, label="EDA (asynchrone)")
ax[0].set_xticks(list(x)); ax[0].set_xticklabels(["p50", "p95", "p99"]); ax[0].set_ylabel("latence de validation (ms)"); ax[0].set_yscale("log"); ax[0].legend(); ax[0].set_title("Latence côté praticien (service notif. en panne 2 % du temps)", fontsize=10)
for i, k in enumerate(m): ax[0].text(i-.2, e["sync"][k]*1.1, f'{e["sync"][k]:.0f}', ha="center", fontsize=9); ax[0].text(i+.2, e["async"][k]*1.1, f'{e["async"][k]:.0f}', ha="center", fontsize=9)
ax[1].bar(["REST synchrone", "EDA"], [e["sync"]["success_rate"]*100, e["async"]["success_rate"]*100], color=[R, G]); ax[1].set_ylim(97, 100.3); ax[1].set_ylabel("validations réussies (%)"); ax[1].set_title("Taux de succès (100 000 requêtes simulées)", fontsize=10)
for i, v in enumerate([e["sync"]["success_rate"]*100, e["async"]["success_rate"]*100]): ax[1].text(i, v+.05, f"{v:.2f} %", ha="center")
plt.tight_layout(); plt.savefig("docs/images/chart_eda_vs_sync.png", dpi=170); plt.close()

c = json.load(open("docs/data/bench_cqrs.json"))
fig, ax = plt.subplots(figsize=(8, 3.8)); lab = ["historique patient", "recherche texte\n(patient)", "requête transverse\n(spécialité+motif)"]
w = [c["write_model_join_history"]["p95_ms"], c["write_model_join_search"]["p95_ms"], c["write_model_join_crosspatient"]["p95_ms"]]
r = [c["read_model_history"]["p95_ms"], c["read_model_search"]["p95_ms"], c["read_model_crosspatient"]["p95_ms"]]
ax.bar([i-.2 for i in range(3)], w, .4, color=O, label="modèle d'écriture (3 jointures)"); ax.bar([i+.2 for i in range(3)], r, .4, color=B, label="modèle de lecture CQRS")
ax.set_xticks(range(3)); ax.set_xticklabels(lab); ax.set_ylabel("latence p95 (ms)"); ax.legend(); ax.set_title(f"SQLite, {c['rows']:,} consultations — avec index sur les deux modèles".replace(",", " "), fontsize=10)
plt.tight_layout(); plt.savefig("docs/images/chart_cqrs_bench.png", dpi=170); plt.close()

f = json.load(open("docs/data/finops.json")); us = [f"{r['users']:,}".replace(",", " ") for r in f]
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
ax[0].bar([i-.2 for i in range(4)], [r["naive_usd_month"] for r in f], .4, color=R, label="naïve (pic 24/7, GPU dédié)"); ax[0].bar([i+.2 for i in range(4)], [r["optim_usd_month"] for r in f], .4, color=G, label="optimisée FinOps")
ax[0].set_xticks(range(4)); ax[0].set_xticklabels(us); ax[0].set_xlabel("utilisateurs actifs"); ax[0].set_ylabel("coût cloud (USD / mois)"); ax[0].legend(); ax[0].set_title("Coût mensuel (modèle à hypothèses)", fontsize=10)
ax[1].bar([i-.2 for i in range(4)], [r["naive_kgco2e_month"] for r in f], .4, color=R); ax[1].bar([i+.2 for i in range(4)], [r["optim_kgco2e_month"] for r in f], .4, color=G)
ax[1].set_xticks(range(4)); ax[1].set_xticklabels(us); ax[1].set_xlabel("utilisateurs actifs"); ax[1].set_ylabel("kg CO₂e / mois"); ax[1].set_title("Empreinte carbone estimée", fontsize=10)
plt.tight_layout(); plt.savefig("docs/images/chart_finops.png", dpi=170); plt.close()
