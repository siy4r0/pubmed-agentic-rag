from pathlib import Path
from docx import Document

doc = Document()
for line in Path("FINAL_RAPOR.md").read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if s.startswith("# "):
        doc.add_heading(s[2:], level=1)
    elif s.startswith("## "):
        doc.add_heading(s[3:], level=2)
    elif s.startswith("### "):
        doc.add_heading(s[4:], level=3)
    elif s == "---" or not s:
        continue
    elif s.startswith("- "):
        doc.add_paragraph(s[2:].replace("**", "").replace("`", ""), style="List Bullet")
    else:
        doc.add_paragraph(s.replace("**", "").replace("`", ""))

doc.save("FINAL_RAPOR.docx")
print("FINAL_RAPOR.docx hazir.")
