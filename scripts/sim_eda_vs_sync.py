"""Simulation Monte-Carlo (temps virtuel, graine fixe) : validation de consultation en REST synchrone
vs EDA, quand le service de notification est dégradé. Hypothèses explicites dans le rapport."""
import json, random
random.seed(42)
N = 100_000
P_DOWN = 0.02           # 2 % du temps le service de notification est indisponible
TIMEOUT_MS = 2000       # timeout client synchrone
OK_NOTIF_MS = (40, 120) # latence nominale notification
CORE_MS = (25, 60)      # latence cœur (écriture)
def core(): return random.uniform(*CORE_MS)
sync_ok = async_ok = 0; sync_lat = []; async_lat = []; delayed = 0
for _ in range(N):
    down = random.random() < P_DOWN
    c = core()
    # synchrone : cœur + notification dans la même requête
    if down:
        sync_lat.append(c + TIMEOUT_MS)           # attend le timeout puis échoue / rollback
    else:
        sync_ok += 1; sync_lat.append(c + random.uniform(*OK_NOTIF_MS))
    # asynchrone : le cœur répond sans attendre ; la notification est retentée
    async_ok += 1; async_lat.append(c + 2)         # +2 ms de publication au bus
    delayed += down
pct = lambda a, q: round(sorted(a)[int(q * len(a))], 1)
res = {"requests": N, "p_downstream_down": P_DOWN,
       "sync": {"success_rate": sync_ok / N, "p50_ms": pct(sync_lat, .5), "p95_ms": pct(sync_lat, .95), "p99_ms": pct(sync_lat, .99)},
       "async": {"success_rate": async_ok / N, "p50_ms": pct(async_lat, .5), "p95_ms": pct(async_lat, .95), "p99_ms": pct(async_lat, .99),
                 "notifications_delayed_then_delivered": delayed}}
json.dump(res, open("docs/data/sim_eda.json", "w"), indent=2); print(json.dumps(res, indent=2))
