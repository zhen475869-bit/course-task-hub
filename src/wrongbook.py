"""内核四：错因归因与练习推荐。

本地规则（默认）：按错因类型标签 + 知识点标签做归类，推荐同知识点练习。
可选大模型：仅当环境变量 WRONGBOOK_LLM=1 且提供 API 配置时才启用，
默认关闭以保证离线可复现（评分 3.1）。

接口说明（可选）：
- 环境变量 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
- 若缺失则自动降级为本地规则，并在返回值中注明 used_llm=False
"""
import os
from collections import Counter

import pandas as pd

# 错因类型 -> 归因说明模板
CAUSE_TEMPLATES = {
    "概念不清": "对基础概念理解不到位，建议回看对应知识点讲解",
    "计算失误": "思路正确但计算出错，建议加强分步验算",
    "审题偏差": "题意理解有偏差，建议圈画关键词再作答",
    "时间不足": "答题时间分配不合理，建议限时训练",
}

# 知识点样例（用于练习推荐的相似度匹配）
KNOWLEDGE_POINTS = ["动态规划", "贪心算法", "分治", "图论", "线性代数", "概率统计", "宏观经济学", "财政学"]


def load_wrong_questions(path) -> pd.DataFrame:
    df = pd.read_csv(path)
    return df


def classify_local(df: pd.DataFrame) -> pd.DataFrame:
    """本地规则归类：按 cause 字段统计，并给出归因说明与练习建议。"""
    df = df.copy()
    df["cause_explain"] = df["cause"].map(CAUSE_TEMPLATES).fillna("需人工复核")
    # 练习推荐：同知识点、不同题目
    recs = []
    for _, r in df.iterrows():
        candidates = df[
            (df["knowledge_point"] == r["knowledge_point"]) &
            (df["question_id"] != r["question_id"])
        ]
        recs.append("、".join(candidates["question_id"].head(3).tolist()) or "暂无同类练习")
    df["recommended_practice"] = recs
    return df


def summary(df: pd.DataFrame) -> dict:
    """错因分布统计，用于图表与报告。"""
    counts = Counter(df["cause"])
    kp_counts = Counter(df["knowledge_point"])
    return {
        "cause_distribution": dict(counts),
        "knowledge_distribution": dict(kp_counts),
        "total": len(df),
    }


def try_llm_enrich(question: str, cause: str) -> str | None:
    """可选大模型增强。默认关闭；失败自动返回 None，由调用方降级。"""
    if os.getenv("WRONGBOOK_LLM", "0") != "1":
        return None
    key = os.getenv("LLM_API_KEY")
    if not key:
        return None
    try:
        import urllib.request
        import json
        base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "user",
                          "content": f"题目：{question}\n错因：{cause}\n请用中文简明讲解错因并给出学习建议。"}],
        }).encode("utf-8")
        req = urllib.request.Request(
            base, data=payload,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except Exception:
        return None  # 任何异常都降级


def run(df: pd.DataFrame) -> dict:
    classified = classify_local(df)
    used_llm = False
    if os.getenv("WRONGBOOK_LLM", "0") == "1":
        first = classified.iloc[0] if not classified.empty else None
        if first is not None:
            enriched = try_llm_enrich(str(first.get("question", "")), str(first.get("cause", "")))
            if enriched:
                classified.loc[classified.index[0], "cause_explain"] = enriched
                used_llm = True
    return {
        "classified": classified,
        "summary": summary(classified),
        "used_llm": used_llm,
    }
