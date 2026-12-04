# -*- coding: utf-8 -*-
"""轻量检索：中文按字/二元组切分，BM25 排序。"""
import math
import os
import re
from collections import Counter

STOP = set("的 了 和 与 及 在 是 为 对 从 到 中 上 下 等 这 那 有 被 将 把 而 并 也 就 都 一个 一种 以及 及其 我们 他们 可以 进行 通过".split())


def tokenize(text):
    text = (text or "").lower()
    tokens = []
    for run in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", text):
        if run[0].isascii():
            tokens.append(run)
        else:
            chars = list(run)
            tokens.extend(chars)
            tokens.extend(chars[i] + chars[i + 1] for i in range(len(chars) - 1))
    return [t for t in tokens if t and t not in STOP]


def split_sentences(text):
    parts = re.split(r"(?<=[。！？!?；;])\s*", text or "")
    return [p.strip() for p in parts if p.strip()]


def chunk_text(text, max_len=280, overlap=60):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    chunks = []
    for para in paras:
        if len(para) <= max_len:
            chunks.append(para)
            continue
        buf = ""
        for sent in split_sentences(para):
            if buf and len(buf) + len(sent) > max_len:
                chunks.append(buf.strip())
                buf = buf[-overlap:] if overlap else ""
            buf += sent
        if buf.strip():
            chunks.append(buf.strip())
    return chunks


def clean_text(text):
    """去掉 Markdown 标题、引用和图片行，避免标题进入检索片段。"""
    lines = []
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("#") or s.startswith(">") or s.startswith("!["):
            continue
        lines.append(line)
    return "\n".join(lines)


def load_documents(docs_dir):
    docs = []
    for name in sorted(os.listdir(docs_dir)):
        if not name.lower().endswith((".md", ".txt")):
            continue
        path = os.path.join(docs_dir, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        title = os.path.splitext(name)[0]
        for line in text.splitlines():
            if line.strip().startswith("# "):
                title = line.strip()[2:].strip()
                break
        doc_id = os.path.splitext(name)[0]
        chunks = chunk_text(clean_text(text))
        docs.append({
            "id": doc_id,
            "title": title,
            "text": text,
            "chunks": [
                {"doc_id": doc_id, "title": title, "text": c, "index": i}
                for i, c in enumerate(chunks)
            ],
        })
    return docs


class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.tfs = []
        self.lengths = []
        self.df = Counter()
        for c in chunks:
            toks = tokenize(c["text"])
            tf = Counter(toks)
            self.tfs.append(tf)
            self.lengths.append(len(toks))
            for t in tf:
                self.df[t] += 1
        self.N = len(chunks)
        self.avgdl = sum(self.lengths) / max(1, self.N)
        self.idf = {
            t: math.log(1 + (self.N - df + 0.5) / (df + 0.5))
            for t, df in self.df.items()
        }

    def search(self, query, top_k=4):
        q_tokens = tokenize(query)
        if not q_tokens or not self.chunks:
            return []
        scores = []
        for i, tf in enumerate(self.tfs):
            score = 0.0
            dl = self.lengths[i] or 1
            for t in set(q_tokens):
                if t not in tf:
                    continue
                f = tf[t]
                score += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                )
            if score > 0:
                scores.append((score, i))
        scores.sort(reverse=True)
        return [dict(self.chunks[i], score=round(s, 3)) for s, i in scores[:top_k]]


def extractive_answer(query, results, max_sentences=3):
    """按句子级 IDF 选句：越少见的查询词权重越高，避免只命中人名。"""
    ignore = {"哪些", "什么", "哪一年", "怎么", "如何", "为什么", "多少", "东西", "做了", "包含", "请问", "一下"}
    q_tokens = set(tokenize(query)) - ignore
    candidates = []
    for r in results:
        for sent in split_sentences(r["text"]):
            if len(sent) < 10 or sent.startswith("#"):
                continue
            if sent.startswith(("访谈对象", "访谈时间", "访谈地点")):
                continue
            candidates.append((sent, r, set(tokenize(sent))))

    if not candidates:
        top = results[0]
        return f'根据检索到的资料：{top["text"][:160]}……（来源：{top["title"]}）'

    df = Counter()
    for _, _, toks in candidates:
        for t in q_tokens & toks:
            df[t] += 1

    n = len(candidates)
    scored = []
    for sent, r, toks in candidates:
        hit = q_tokens & toks
        if not hit:
            continue
        score = sum(math.log(1 + n / (1 + df[t])) for t in hit)
        scored.append((score, sent, r))
    scored.sort(key=lambda x: -x[0])

    seen = set()
    out = []
    for _, sent, r in scored:
        key = sent[:40]
        if key in seen:
            continue
        seen.add(key)
        out.append(f"{sent}（来源：{r['title']}）")
        if len(out) >= max_sentences:
            break

    if not out:
        top = results[0]
        out = [f'{top["text"][:160]}……（来源：{top["title"]}）']
    return "根据检索到的资料：" + " ".join(out)
