import streamlit as st
import pandas as pd
from datetime import datetime
from stock_sentiment_cloud import analyze_stocks, generate_summary, API_KEY

st.set_page_config(
    page_title="股票综合分析",
    page_icon="📈",
    layout="wide"
)

st.title("📈 股票综合分析")
st.caption("实时行情 + 技术面 + 新闻/公告情绪")

if not API_KEY:
    st.error("未检测到 API_KEY，请在 Secrets 中配置")
    st.stop()

with st.sidebar:
    st.header("分析配置")
    stocks_input = st.text_area(
        "股票代码（每行一个）",
        value="000001\n600519\n000858\n601318",
        height=140
    )
    max_news = st.slider("每只股票新闻数量", 3, 15, 6)
    run_button = st.button("开始分析", type="primary", use_container_width=True)

if run_button:
    stock_list = [s.strip() for s in stocks_input.split("\n") if s.strip()]
    
    if not stock_list:
        st.error("请至少输入一个股票代码")
    else:
        with st.spinner(f"正在分析 {len(stock_list)} 只股票，请稍候..."):
            df_detail, df_summary = analyze_stocks(stock_list, max_news)
        
        if df_summary.empty:
            st.warning("未获取到有效数据")
        else:
            st.success("分析完成")
            
            # 汇总卡片
            st.subheader("综合概览")
            st.dataframe(df_summary, use_container_width=True, hide_index=True)
            
            # 详细内容
            if not df_detail.empty:
                st.subheader("新闻 / 公告详情")
                st.dataframe(df_detail, use_container_width=True, hide_index=True)
                
                csv = df_detail.to_csv(index=False).encode('utf-8-sig')
                st.download_button(
                    "下载详细结果",
                    data=csv,
                    file_name=f"分析_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                    mime="text/csv"
                )
            
            with st.expander("文本汇总"):
                st.markdown(generate_summary(df_summary))

else:
    st.info("在左侧输入股票代码后点击「开始分析」")
    st.markdown("""
    **功能说明**
    - 显示实时股价和涨跌幅
    - 判断是否站上 5日 / 20日均线
    - 分析最新新闻和公告的情绪
    - 仅供参考，不构成投资建议
    """)
