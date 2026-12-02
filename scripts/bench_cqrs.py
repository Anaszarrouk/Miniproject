"""Mesure réelle (SQLite) : requête d'historique sur modèle normalisé (jointures) vs vue CQRS dénormalisée."""
import json, random, sqlite3, statistics, time
random.seed(7)
N_PAT, N_DOC, N = 20_000, 500, 400_000
db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE patients(id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE practitioners(id INTEGER PRIMARY KEY, name TEXT, specialty TEXT);
CREATE TABLE consultations(id INTEGER PRIMARY KEY, patient_id INT, practitioner_id INT, start TEXT, reason TEXT, status TEXT);
CREATE INDEX ix_c_pat ON consultations(patient_id);
CREATE INDEX ix_c_reason ON consultations(reason, start);
CREATE TABLE history_view(id INTEGER PRIMARY KEY, patient_id INT, patient_name TEXT, practitioner_name TEXT, specialty TEXT, start TEXT, reason TEXT, status TEXT, search_text TEXT);
CREATE INDEX ix_v_reason ON history_view(specialty, reason, start);
CREATE INDEX ix_v_pat ON history_view(patient_id, start DESC);
""")
reasons = ["palpitations", "fièvre persistante", "suivi diabète", "toux", "douleur thoracique", "renouvellement ordonnance"]
db.executemany("INSERT INTO patients VALUES(?,?)", [(i, f"Patient {i}") for i in range(N_PAT)])
db.executemany("INSERT INTO practitioners VALUES(?,?,?)", [(i, f"Dr {i}", random.choice(["cardio", "généraliste", "endocrino"])) for i in range(N_DOC)])
rows = [(i, random.randrange(N_PAT), random.randrange(N_DOC), f"2026-{random.randint(1,12):02d}-{random.randint(1,28):02d}T10:00", random.choice(reasons), "VALIDATED") for i in range(N)]
db.executemany("INSERT INTO consultations VALUES(?,?,?,?,?,?)", rows)
db.execute("""INSERT INTO history_view SELECT c.id, c.patient_id, p.name, d.name, d.specialty, c.start, c.reason, c.status,
              lower(p.name||' '||d.name||' '||d.specialty||' '||c.reason) FROM consultations c
              JOIN patients p ON p.id=c.patient_id JOIN practitioners d ON d.id=c.practitioner_id""")
db.commit()

def timeit(sql, mk, n=400):
    ts = []
    for _ in range(n):
        a = mk(); t = time.perf_counter(); db.execute(sql, a).fetchall(); ts.append((time.perf_counter() - t) * 1000)
    ts.sort(); return {"p50_ms": round(statistics.median(ts), 3), "p95_ms": round(ts[int(.95 * n)], 3)}

pat = lambda: (random.randrange(N_PAT),)
patq = lambda: (random.randrange(N_PAT), "%cardio%")
res = {
 "rows": N,
 "write_model_join_history": timeit("""SELECT c.id,p.name,d.name,c.start,c.reason,c.status FROM consultations c
   JOIN patients p ON p.id=c.patient_id JOIN practitioners d ON d.id=c.practitioner_id
   WHERE c.patient_id=? ORDER BY c.start DESC LIMIT 50""", pat),
 "read_model_history": timeit("SELECT * FROM history_view WHERE patient_id=? ORDER BY start DESC LIMIT 50", pat),
 "write_model_join_search": timeit("""SELECT c.id,p.name,d.name,c.start,c.reason FROM consultations c
   JOIN patients p ON p.id=c.patient_id JOIN practitioners d ON d.id=c.practitioner_id
   WHERE c.patient_id=? AND lower(p.name||' '||d.name||' '||d.specialty||' '||c.reason) LIKE ? ORDER BY c.start DESC LIMIT 50""", patq),
 "read_model_search": timeit("SELECT * FROM history_view WHERE patient_id=? AND search_text LIKE ? ORDER BY start DESC LIMIT 50", patq),
}
# Requête transverse (agenda/analytique praticien) : spécialité + motif + période, tous patients confondus
mk3 = lambda: ("cardio", "palpitations", "2026-06-01")
res["write_model_join_crosspatient"] = timeit("""SELECT c.id,p.name,d.name,c.start FROM consultations c JOIN patients p ON p.id=c.patient_id
   JOIN practitioners d ON d.id=c.practitioner_id WHERE d.specialty=? AND c.reason=? AND c.start>=? ORDER BY c.start DESC LIMIT 50""", mk3, n=40)
res["read_model_crosspatient"] = timeit("SELECT * FROM history_view WHERE specialty=? AND reason=? AND start>=? ORDER BY start DESC LIMIT 50", mk3, n=40)
json.dump(res, open("docs/data/bench_cqrs.json", "w"), indent=2, ensure_ascii=False)
print(json.dumps(res, indent=2, ensure_ascii=False))
