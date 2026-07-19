import zipfile, re, sys, os

path = r"c:\Users\29478.000\Desktop\re\基于机器学习的德国信用风险预测及模型比较分析--最终版.pptx"

z = zipfile.ZipFile(path)
names = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]

def num(n):
    return int(re.search(r"slide(\d+)\.xml", n).group(1))

names.sort(key=num)

out = []
for n in names:
    data = z.read(n).decode("utf-8", "ignore")
    # 提取 <a:t>...</a:t> 文本
    texts = re.findall(r"<a:t>(.*?)</a:t>", data, re.S)
    texts = [t for t in texts if t.strip()]
    out.append("===== SLIDE %d =====" % num(n))
    out.extend(texts)
    out.append("")

result = "\n".join(out)
with open(r"c:\Users\29478.000\Desktop\re\_slides_text.txt", "w", encoding="utf-8") as f:
    f.write(result)

print("slides:", len(names))
print(result)