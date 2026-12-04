# -*- coding: utf-8 -*-
"""文献智能化处理 Demo：检索、问答、时间轴与实体抽取。"""
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_env(path):
    """读取同目录 .env，避免额外依赖；已存在的环境变量优先。"""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, value)


load_env(os.path.join(BASE_DIR, ".env"))

from flask import Flask, jsonify, render_template, request

import extract
import llm
from rag import BM25, extractive_answer, load_documents

DATA_DIR = os.path.join(BASE_DIR, "data", "docs")

app = Flask(__name__)
DOCS = load_documents(DATA_DIR)
ALL_CHUNKS = [c for d in DOCS for c in d["chunks"]]
INDEX = BM25(ALL_CHUNKS)


def doc_meta(doc):
    years = [int(y) for y in re.findall(r"(?:19|20)\d{2}", doc["text"])]
    return {
        "id": doc["id"],
        "title": doc["title"],
        "summary": extract.doc_summary(doc),
        "chars": len(doc["text"]),
        "chunks": len(doc["chunks"]),
        "year_from": min(years) if years else None,
        "year_to": max(years) if years else None,
        "text": doc["text"],
    }


@app.route("/")
def home():
    return render_template(
        "index.html",
        docs=[doc_meta(d) for d in DOCS],
        llm_enabled=llm.enabled(),
        total_chunks=len(ALL_CHUNKS),
    )


@app.route("/api/health")
def health():
    return jsonify({
        "ok": True,
        "docs": len(DOCS),
        "chunks": len(ALL_CHUNKS),
        "llm": llm.enabled(),
        "mode": "llm" if llm.enabled() else "extractive",
    })


@app.route("/api/documents")
def documents():
    return jsonify({"documents": [doc_meta(d) for d in DOCS]})


@app.route("/api/ask", methods=["POST"])
def ask():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()
    if not question:
        return jsonify({"error": "question 不能为空"}), 400
    results = INDEX.search(question, top_k=4)
    if not results:
        return jsonify({
            "answer": "没有在文档库中检索到相关内容。可以换一个问法，或先上传相关文档。",
            "mode": "extractive",
            "citations": [],
        })
    mode = "extractive"
    try:
        if llm.enabled():
            text = llm.answer(question, results)
            mode = "llm"
        else:
            text = extractive_answer(question, results)
    except Exception as exc:
        text = extractive_answer(question, results)
        mode = "extractive"
        app.logger.warning("LLM fallback: %s", exc)
    citations = []
    seen = set()
    for r in results:
        if r["doc_id"] in seen:
            continue
        seen.add(r["doc_id"])
        citations.append({
            "doc_id": r["doc_id"],
            "title": r["title"],
            "snippet": r["text"][:180] + ("……" if len(r["text"]) > 180 else ""),
            "score": r["score"],
        })
    return jsonify({"answer": text, "mode": mode, "citations": citations})


@app.route("/api/timeline")
def timeline():
    return jsonify({"events": extract.extract_timeline(DOCS)})


def timelinejs_data():
    events = extract.extract_timeline(DOCS)
    tl_events = []
    for i, e in enumerate(events):
        tl_events.append({
            "unique_id": f'{e["doc"]}-{e["year"]}-{i}',
            "start_date": {"year": e["year"]},
            "text": {"headline": f'{e["year"]} 年', "text": e["event"]},
            "group": e["doc"],
        })
    return {
        "title": {
            "text": {
                "headline": "临江工业遗产时间轴",
                "text": "文献智能化处理 Demo · TimelineJS 视图",
            }
        },
        "events": tl_events,
        "scale": "human",
    }


@app.route("/timelinejs")
def timelinejs_view():
    data = timelinejs_data()
    return render_template("timelinejs.html", data=data, count=len(data["events"]))


@app.route("/api/timelinejs")
def timelinejs_api():
    return jsonify(timelinejs_data())


@app.route("/api/entities")
def entities():
    return jsonify(extract.extract_entities(DOCS))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5010"))
    app.run(host="127.0.0.1", port=port, debug=False)
