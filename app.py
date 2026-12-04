import streamlit as st
import pandas as pd
from datetime import datetime
from stock_sentiment_cloud import analyze_stocks, generate_summary, API_KEY

st.set_page_config(page_title="股票情绪分析", page_icon="📈", layout="wide")

st.title("📈 股票情绪分析")
st.caption("基于新闻的情绪分析 | 仅供参考")

if not API_KEY:
    st.error("未检测到 API_KEY")
    st.stop()

with st.sidebar:
    st.header("配置")
    stocks_input = st.text_area("股票代码（每行一个）", value="000001\n600519", height=120)
    max_news = st.slider("每只股票新闻数", 3, 10, 5)
    run_button = st.button("开始分析", type="primary", use_container_width=True)

if run_button:
    stock_list = [s.strip() for s in stocks_input.split("\n") if s.strip()]
    if not stock_list:
        st.error("请输入股票代码")
    else:
        with st.spinner(f"正在分析 {len(stock_list)} 只股票..."):
            df_detail, df_summary = analyze_stocks(stock_list, max_news)
        
        if df_summary.empty:
            st.warning("未获取到数据")
        else:
            st.success("分析完成")
            st.subheader("综合概览")
            st.dataframe(df_summary, use_container_width=True, hide_index=True)
            
            if not df_detail.empty:
                st.subheader("新闻详情")
                st.dataframe(df_detail, use_container_width=True, hide_index=True)
                
                csv = df_detail.to_csv(index=False).encode('utf-8-sig')
                st.download_button("下载结果", data=csv, file_name=f"分析_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv")
            
            with st.expander("文本汇总"):
                st.markdown(generate_summary(df_summary))
else:
    st.info("在左侧输入股票代码后点击「开始分析」")
    st.markdown("**说明**：仅分析新闻情绪，行情数据因网络限制暂不获取。")
