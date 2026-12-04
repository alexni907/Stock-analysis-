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

DEFAULT_STOCKS = ["000001", "600519", "000858", "601318", "300750"]
MAX_NEWS_PER_STOCK = 8
# ===============================================

def get_realtime_quote(symbol: str) -> dict:
    """获取实时行情（优先新浪，备用东财，带超时保护）"""
    # 方法1：新浪
    try:
        sina_symbol = f"sh{symbol}" if symbol.startswith("6") else f"sz{symbol}"
        df = ak.stock_zh_a_spot()
        if df is not None and not df.empty:
            row = df[df["代码"] == sina_symbol]
            if not row.empty:
                return {
                    "最新价": round(float(row["最新价"].values[0]), 2),
                    "涨跌幅": f"{float(row['涨跌幅'].values[0]):.2f}%"
                }
    except Exception:
        pass
    
    # 方法2：东财（单次尝试）
    try:
        df = ak.stock_zh_a_spot_em()
        if df is not None and not df.empty:
            row = df[df["代码"] == symbol]
            if not row.empty:
                return {
                    "最新价": round(float(row["最新价"].values[0]), 2),
                    "涨跌幅": f"{float(row['涨跌幅'].values[0]):.2f}%"
                }
    except Exception:
        pass
    
    return {"最新价": "-", "涨跌幅": "-"}

def get_technical_status(symbol: str) -> dict:
    """简单技术面（优先新浪，失败则跳过）"""
    try:
        sina_symbol = f"sh{symbol}" if symbol.startswith("6") else f"sz{symbol}"
        df = ak.stock_zh_a_daily(symbol=sina_symbol, adjust="qfq")
        if df is None or len(df) < 20:
            df = ak.stock_zh_a_hist(symbol=symbol, period="daily", adjust="qfq")
        
        if df is None or len(df) < 20:
            return {"5日均线": "-", "20日均线": "-", "技术状态": "数据不足"}
        
        df = df.tail(30)
        close_col = "close" if "close" in df.columns else "收盘"
        ma5 = df[close_col].tail(5).mean()
        ma20 = df[close_col].tail(20).mean()
        latest = df[close_col].iloc[-1]
        
        status = []
        status.append("站上5日" if latest > ma5 else "跌破5日")
        status.append("站上20日" if latest > ma20 else "跌破20日")
            
        return {
            "5日均线": round(ma5, 2),
            "20日均线": round(ma20, 2),
            "技术状态": " / ".join(status)
        }
    except Exception:
        return {"5日均线": "-", "20日均线": "-", "技术状态": "获取失败"}

def get_announcements(symbol: str, max_num: int = 5) -> pd.DataFrame:
    """获取最新公告"""
    try:
        df = ak.stock_notice_report(symbol=symbol)
        if df is None or df.empty:
            return pd.DataFrame()
        return df.head(max_num)
    except:
        return pd.DataFrame()

def analyze_sentiment(text: str, extra_context: str = "") -> str:
    if not API_KEY:
        return "未配置API_KEY"
    
    prompt = f"""你是资深A股短线分析师，专注判断信息对股价的真实短期影响。

当前背景信息：
{extra_context}

待分析内容：
{text}

判断规则（必须严格遵守）：
- 只认可有实质影响的信息（业绩超预期、重大政策、大额订单、监管处罚、资金面变化等）
- 普通利好宣传、重复消息、市场传闻 → 判为中性或低强度
- 如果信息模糊、影响有限，直接判中性
- 区分“真实利好”和“情绪炒作”

请严格按以下格式输出，不要多余内容：
情绪：正面 / 中性 / 负面
强度：1-5（1=影响极小，5=重大影响）
影响方向：短期利好 / 短期利空 / 影响有限
理由：用一句话说明核心依据（不超过30字）"""

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.05,
        "max_tokens": 150
    }
    
    try:
        resp = requests.post(f"{API_BASE}/chat/completions", headers=headers, json=payload, timeout=60)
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

def analyze_stocks(stock_list: list, max_news: int = 8) -> tuple:
    """返回：详细结果DataFrame + 汇总信息列表"""
    all_results = []
    summary_list = []
    
    for symbol in stock_list:
        # 实时行情 + 技术面（失败不影响继续）
        quote = get_realtime_quote(symbol)
        tech = get_technical_status(symbol)
        
        # 新闻
        news_df = pd.DataFrame()
        try:
            news_df = ak.stock_news_em(symbol=symbol).head(max_news)
        except Exception:
            pass
        
        # 公告
        notice_df = get_announcements(symbol, 3)
        
        # 构建背景信息
        context = f"最新价：{quote['最新价']}，涨跌幅：{quote['涨跌幅']}，技术状态：{tech['技术状态']}"
        
        # 分析新闻
        news_scores = []
        if not news_df.empty:
            for _, row in news_df.iterrows():
                title = str(row.get("新闻标题", ""))
                content = str(row.get("新闻内容", title))
                if len(title) < 8:
                    continue
                try:
                    raw = analyze_sentiment(f"{title}\n{content}", context)
                    parsed = parse_sentiment(raw)
                    
                    if parsed["得分"] == 0 and "影响有限" in parsed["影响方向"]:
                        continue
                        
                    news_scores.append(parsed["得分"])
                    
                    all_results.append({
                        "股票代码": symbol,
                        "类型": "新闻",
                        "时间": str(row.get("发布时间", "")),
                        "标题": title,
                        "情绪": parsed["情绪"],
                        "得分": parsed["得分"],
                        "影响方向": parsed["影响方向"],
                        "理由": parsed["理由"]
                    })
                    time.sleep(0.2)
                except Exception:
                    continue
        
        # 分析公告
        if not notice_df.empty:
            for _, row in notice_df.iterrows():
                title = str(row.get("公告标题", row.get("标题", "")))
                if len(title) < 6:
                    continue
                try:
                    raw = analyze_sentiment(title, context)
                    parsed = parse_sentiment(raw)
                    if parsed["得分"] == 0 and "影响有限" in parsed["影响方向"]:
                        continue
                    news_scores.append(parsed["得分"])
                    
                    all_results.append({
                        "股票代码": symbol,
                        "类型": "公告",
                        "时间": str(row.get("公告日期", row.get("日期", ""))),
                        "标题": title,
                        "情绪": parsed["情绪"],
                        "得分": parsed["得分"],
                        "影响方向": parsed["影响方向"],
                        "理由": parsed["理由"]
                    })
                    time.sleep(0.2)
                except Exception:
                    continue
        
        # 汇总
        total_score = sum(news_scores) if news_scores else 0
        summary_list.append({
            "股票代码": symbol,
            "最新价": quote["最新价"],
            "涨跌幅": quote["涨跌幅"],
            "技术状态": tech["技术状态"],
            "情绪得分": total_score,
            "新闻数": len(news_df) if not news_df.empty else 0,
            "公告数": len(notice_df) if not notice_df.empty else 0
        })
    
    return pd.DataFrame(all_results), pd.DataFrame(summary_list)

def generate_summary(summary_df: pd.DataFrame) -> str:
    if summary_df.empty:
        return "暂无数据"
    lines = ["# 股票分析汇总\n"]
    for _, row in summary_df.iterrows():
        lines.append(f"## {row['股票代码']}")
        lines.append(f"- 最新价：{row['最新价']}　涨跌幅：{row['涨跌幅']}")
        lines.append(f"- 技术状态：{row['技术状态']}")
        lines.append(f"- 情绪得分：{row['情绪得分']}\n")
    return "\n".join(lines)
