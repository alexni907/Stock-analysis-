import akshare as ak
import pandas as pd
import requests
import json
from datetime import datetime
import time
import streamlit as st

# ==================== 配置区 ====================
try:
    API_KEY = st.secrets.get("API_KEY", "")
    API_BASE = st.secrets.get("API_BASE", "https://api.deepseek.com/v1")
    MODEL_NAME = st.secrets.get("MODEL_NAME", "deepseek-chat")
except:
    API_KEY = ""
    API_BASE = "https://api.deepseek.com/v1"
    MODEL_NAME = "deepseek-chat"

# ===============================================

def analyze_sentiment(text: str) -> str:
    if not API_KEY:
        return "未配置API_KEY"
    
    prompt = f"""你是资深A股分析师。请分析以下新闻对股价的短期影响。

新闻内容：
{text}

请严格按格式输出：
情绪：正面 / 中性 / 负面
强度：1-5
影响方向：短期利好 / 短期利空 / 影响有限
理由：一句话说明"""

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 150
    }
    
    try:
        resp = requests.post(f"{API_BASE}/chat/completions", headers=headers, json=payload, timeout=30)
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"分析失败: {str(e)}"

def parse_sentiment(result: str) -> dict:
    emotion = "中性"
    score = 0
    direction = "影响有限"
    
    if "正面" in result:
        emotion = "正面"
        score = 1
    elif "负面" in result:
        emotion = "负面"
        score = -1

    strength = 3
    for i in range(1, 6):
        if f"强度：{i}" in result or f"强度: {i}" in result:
            strength = i
            break

    if "短期利好" in result:
        direction = "短期利好"
    elif "短期利空" in result:
        direction = "短期利空"

    return {
        "情绪": emotion,
        "得分": score * strength,
        "影响方向": direction,
        "理由": result
    }

def analyze_stocks(stock_list: list, max_news: int = 6) -> tuple:
    all_results = []
    summary_list = []
    
    for symbol in stock_list:
        news_df = pd.DataFrame()
        try:
            news_df = ak.stock_news_em(symbol=symbol).head(max_news)
        except:
            pass
        
        news_scores = []
        if not news_df.empty:
            for _, row in news_df.iterrows():
                title = str(row.get("新闻标题", ""))
                content = str(row.get("新闻内容", title))
                if len(title) < 5:
                    continue
                try:
                    raw = analyze_sentiment(f"{title}\n{content}")
                    parsed = parse_sentiment(raw)
                    news_scores.append(parsed["得分"])
                    
                    all_results.append({
                        "股票代码": symbol,
                        "时间": str(row.get("发布时间", "")),
                        "标题": title,
                        "情绪": parsed["情绪"],
                        "得分": parsed["得分"],
                        "影响方向": parsed["影响方向"]
                    })
                    time.sleep(0.3)
                except:
                    continue
        
        total_score = sum(news_scores) if news_scores else 0
        summary_list.append({
            "股票代码": symbol,
            "情绪得分": total_score,
            "新闻数": len(news_df) if not news_df.empty else 0
        })
    
    return pd.DataFrame(all_results), pd.DataFrame(summary_list)

def generate_summary(summary_df: pd.DataFrame) -> str:
    if summary_df.empty:
        return "暂无数据"
    lines = ["# 股票情绪分析\n"]
    for _, row in summary_df.iterrows():
        lines.append(f"## {row['股票代码']}")
        lines.append(f"- 情绪得分：{row['情绪得分']}")
        lines.append(f"- 新闻数：{row['新闻数']}\n")
    return "\n".join(lines)
