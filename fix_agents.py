p = "agents.py"
s = open(p, encoding="utf-8-sig").read()
old = "is_emergency, emergency_msg = check_emergency(user_query)"
new = (
    "em_res = check_emergency(user_query); "
    "is_emergency = bool(getattr(em_res, 'is_emergency', getattr(em_res, 'triggered', False))); "
    "emergency_msg = str(getattr(em_res, 'message', getattr(em_res, 'response', 'Acil durum tespit edildi.')))"
)
open(p, "w", encoding="utf-8-sig").write(s.replace(old, new))
print("agents.py guncellendi:", s.count(old))
