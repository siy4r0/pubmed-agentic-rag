import json
import time
from pathlib import Path
from evaluation import BaselineEvaluator, EVALUATION_QUESTIONS

ev = BaselineEvaluator()
out_path = Path("evaluation_results.json")
existing = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else []
done_ids = {r.get("ID") for r in existing if r.get("ID")}

for q in EVALUATION_QUESTIONS:
    qid = q.get("id")
    if qid in done_ids:
        continue
    for attempt in range(1, 5):
        try:
            rows = ev.evaluate_questions([q])
            existing.extend(rows)
            done_ids.add(qid)
            out_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[{len(done_ids)}/{len(EVALUATION_QUESTIONS)}] {qid} tamam")
            break
        except Exception as exc:
            print(f"[{qid}] deneme {attempt} -> {type(exc).__name__}: {str(exc)[:180]}")
            if attempt < 4:
                print("65 sn bekleniyor...")
                time.sleep(65)
            else:
                print(f"[{qid}] atlandi.")
    time.sleep(8)

print("Kaydedilen toplam soru:", len(existing))
