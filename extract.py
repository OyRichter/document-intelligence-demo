# -*- coding: utf-8 -*-
"""从文档中抽取时间轴与简单实体，用于演示结构化展示。"""
import re
from collections import Counter

YEAR_RE = re.compile(r"(?:(19|20)\d{2})\s*年?")
ORG_RE = re.compile(r"[\u4e00-\u9fff]{2,12}(?:机械厂|工厂|档案馆|大学|学院|研究所|博物馆|政府|委员会|协会|医院|银行|公司)")
PLACE_RE = re.compile(r"[\u4e00-\u9fff]{2,10}(?:市|区|县|镇|村|街道|园区)")
QUOTE_RE = re.compile(r"《[^》]{2,30}》")

BAD_ENTITY = ("的", "和", "是", "在", "为", "与", "及", "被", "成", "了", "当时", "规模",
              "主要", "部分", "企业", "进行", "成为", "作为", "以及", "建设", "重点", "年代", "世纪")

PREFIXES = sorted((
    "规划范围包括", "包括", "将", "把", "对", "在", "由", "从", "到", "向", "为", "是",
    "移至", "迁至", "位于", "进入", "更名为", "启动", "建设", "列为", "来自", "以及", "和", "与", "及",
), key=len, reverse=True)


def _valid_entity(name):
    return len(name) >= 3 and not any(bad in name for bad in BAD_ENTITY)


def _trim_entity(name):
    changed = True
    while changed:
        changed = False
        for prefix in PREFIXES:
            if name.startswith(prefix) and len(name) - len(prefix) >= 3:
                name = name[len(prefix):]
                changed = True
                break
    return name


def _clean_text(text):
    lines = []
    for line in (text or "").splitlines():
        s = line.strip()
        if s.startswith("#") or s.startswith("!["):
            continue
        lines.append(s)
    return "\n".join(lines)


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[。！？!?；;])\s*", text or "") if s.strip()]


def extract_timeline(docs):
    events = []
    seen = set()
    for doc in docs:
        for sent in _sentences(_clean_text(doc["text"])):
            if len(sent) < 12:
                continue
            if sent.startswith(("访谈对象", "访谈时间", "访谈地点")):
                continue
            m = YEAR_RE.search(sent)
            if not m:
                continue
            year = int(m.group(0).replace("年", "").strip())
            if not (1900 <= year <= 2100):
                continue
            event = sent
            if len(event) > 110:
                event = event[:110] + "……"
            key = (year, event[:50])
            if key in seen:
                continue
            seen.add(key)
            events.append({"year": year, "event": event, "doc": doc["title"]})
    events.sort(key=lambda x: (x["year"], x["doc"]))
    return events


def extract_entities(docs):
    orgs, places, quotes = Counter(), Counter(), Counter()
    for doc in docs:
        text = _clean_text(doc["text"])
        orgs.update(n for n in (_trim_entity(x) for x in ORG_RE.findall(text)) if _valid_entity(n))
        places.update(n for n in (_trim_entity(x) for x in PLACE_RE.findall(text)) if _valid_entity(n))
        quotes.update(QUOTE_RE.findall(text))
    return {
        "organizations": [{"name": k, "count": v} for k, v in orgs.most_common(12)],
        "places": [{"name": k, "count": v} for k, v in places.most_common(12)],
        "quotes": [{"name": k, "count": v} for k, v in quotes.most_common(12)],
    }


def doc_summary(doc):
    text = re.sub(r"\s+", " ", _clean_text(doc["text"])).strip()
    return text[:180] + ("……" if len(text) > 180 else "")
