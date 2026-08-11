import fitz
import sys

doc = fitz.open(r"d:\re\The_Illusion_of_Dark_Forces_Full_Paper.pdf")
print("PAGES:", doc.page_count)
print("META:", doc.metadata)
print("=" * 80)

out = []
for i, page in enumerate(doc):
    text = page.get_text()
    out.append(f"\n===== PAGE {i+1} =====\n{text}")

full = "".join(out)
with open(r"d:\re\_paper_text.txt", "w", encoding="utf-8") as f:
    f.write(full)

print("TOTAL CHARS:", len(full))
print("=" * 80)
print(full[:6000])