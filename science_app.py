import sys
import io
import os
import streamlit as st
import pandas as pd
import json

# 1. 强制环境编码为 UTF-8，防止 Windows 环境报错
os.environ["PYTHONUTF8"] = "1"
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from science_main import science_app, load_pdf_text  # 导入后端大脑

# 2. 网页标题配置
st.set_page_config(page_title="Aaru 科研文献自动化工厂", layout="wide")
st.title("🧪 Aaru: 文献数据自动化提取与审计平台")
st.markdown("---")

# 3. 侧边栏：上传与配置
st.sidebar.header("📂 任务配置")
uploaded_file = st.sidebar.file_uploader("上传 Nature/Cell/Science 论文 (PDF)", type="pdf")
st.sidebar.info("📌 筛选标准：\n- pKa: 6.6-7.0\n- Size: 60-120nm\n- PDI < 0.20")

# 4. 主界面逻辑
if uploaded_file is not None:
    # 确保 papers 文件夹存在
    if not os.path.exists("papers"):
        os.makedirs("papers")
        
    # 存储所有提取到的脂质数据
    all_extracted_data = []
    
    with st.status("正在解析文献并进行多智能体审计...", expanded=True) as status:
        # 保存并解析 PDF
        file_path = f"papers/{uploaded_file.name}"
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        pdf_text = load_pdf_text(file_path)
        st.write("✅ PDF 文本解析完成")
        
        # 运行 LangGraph 提取流
        for event in science_app.stream({"pdf_context": pdf_text, "messages": []}):
            for key, value in event.items():
                if key == "extractor":
                    st.write("📝 提取员已锁定实验数据点...")
                elif key == "auditor":
                    # 从 auditor 节点获取解析后的列表数据
                    if "extracted_data" in value:
                        data = value["extracted_data"]
                        if isinstance(data, list):
                            all_extracted_data.extend(data)
                        else:
                            all_extracted_data.append(data)
                    
                    status_icon = "✅" if value.get("is_qualified") else "⚠️"
                    st.write(f"{status_icon} 审计员已完成指标对齐")
        
        status.update(label="提取任务完成！", state="complete", expanded=False)

    # --- 结果展示区 (必须保持在 if uploaded_file 的缩进内) ---
    st.subheader("📊 结构化数据报表 (SMILES 核心视图)")

    if all_extracted_data:
        df = pd.DataFrame(all_extracted_data)
        
        # 1. 调整列顺序，确保 SMILES 放在第一列
        cols = ['SMILES', 'Headgroup', 'Linker', 'Tail', 'pKa', 'size', 'PDI', 'TE_Luc']
        # 过滤掉不存在的列并排序
        df = df.reindex(columns=[c for c in cols if c in df.columns])
        
        # 2. 使用 st.dataframe 并隐藏索引
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        # 3. 导出功能
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 下载结构化科研数据 (CSV)",
            data=csv,
            file_name='extracted_lipid_data.csv',
            mime='text/csv',
        )
    else:
        st.error("未发现符合 6.6-7.0 pKa 标准的数据，请调整 PDF 或 Prompt。")

else:
    # 5. 未上传文件时的显示
    st.warning("请在侧边栏上传 PDF 文件以启动模拟。")
    st.image("https://via.placeholder.com/800x400.png?text=Awaiting+Nature+Communication+PDF", caption="等待文献输入...")