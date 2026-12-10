p = "evaluation.py"
s = open(p, encoding="utf-8-sig").read()
old = "is_emerg, emerg_msg = check_emergency(question)"
new = (
    "r = check_emergency(question); "
    "is_emerg = bool(getattr(r, 'is_emergency', getattr(r, 'triggered', False))); "
    "emerg_msg = str(getattr(r, 'message', getattr(r, 'response', 'Acil durum tespit edildi.')))"
)
open(p, "w", encoding="utf-8-sig").write(s.replace(old, new))
print("Guncellendi:", s.count(old))
