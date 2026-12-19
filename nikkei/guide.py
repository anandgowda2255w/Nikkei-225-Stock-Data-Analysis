"""Only fixed educational questions leave the machine. Output is a checked concept ID."""

import os, json
from urllib.parse import urlsplit
import requests

TOPICS = {
    "variance": (
        "Why does a low volatility MAE coexist with high QLIKE?",
        "ボラティリティのMAEが低くてもQLIKEが高いのはなぜ？",
        "QLIKE penalizes understated variance on large moves. Absolute error gives those observations less weight.",
        "QLIKEは大きな変動時の分散の過小評価を重く扱います。絶対誤差とは評価の重点が異なります。",
    ),
    "cost": (
        "What does turnover cost?",
        "売買回転率と費用の関係は？",
        "Each change of position incurs fees and slippage. Compare the same strategy at zero and ten basis points per side.",
        "ポジション変更のたびに手数料とスリッページが発生します。片道0と10ベーシスポイントの結果を比較してください。",
    ),
    "drift": (
        "What does a shift alert mean?",
        "分布の変化とは？",
        "The return distribution differs from the reference period. Check sample size and market conditions before considering retraining.",
        "参照期間とリターンの分布が異なります。再学習の前に標本数と市場環境を確認してください。",
    ),
}
HOSTS = {
    "openai": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
    "deepseek": "https://api.deepseek.com/v1",
}


def explain(topic, ja):
    question = TOPICS[topic][int(ja)]
    answer = TOPICS[topic][2 + int(ja)]
    model = os.getenv("LLM_MODEL")
    key = os.getenv("LLM_API_KEY", "")
    if not model:
        return answer, "Offline"
    provider = os.getenv("LLM_PROVIDER") or next(
        (
            v
            for k, v in [
                ("gsk_", "groq"),
                ("sk-or-", "openrouter"),
                ("sk-proj-", "openai"),
                ("AIza", "gemini"),
            ]
            if key.startswith(k)
        ),
        None,
    )
    url = (os.getenv("LLM_BASE_URL") or HOSTS.get(provider, "")).rstrip("/")
    try:
        if not (
            (key and url.startswith("https://"))
            or urlsplit(url).hostname
            in {"localhost", "127.0.0.1", "host.docker.internal"}
        ):
            return answer, "Offline"
        messages = [
            {
                "role": "system",
                "content": 'Match the educational question to an approved explanation. JSON only: {"id":"cost"} or {"id":"variance"} or {"id":"drift"}.',
            },
            {"role": "user", "content": question},
        ]
        r = requests.post(
            url + "/chat/completions",
            headers={"Authorization": "Bearer " + key} if key else {},
            json=dict(model=model, messages=messages, max_tokens=40, temperature=0),
            timeout=8,
            allow_redirects=False,
        )
        r.raise_for_status()
        if json.loads(r.json()["choices"][0]["message"]["content"])["id"] == topic:
            return answer, model
    except (requests.RequestException, TypeError, KeyError, IndexError, ValueError):
        pass
    return answer, "Offline"
