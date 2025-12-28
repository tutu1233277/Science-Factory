import sys
import io

# 强制设置环境编码为 UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import fitz  # PyMuPDF
import json
import os
import os
os.environ["PYTHONUTF8"] = "1"
from typing import Annotated, TypedDict
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END

# 1. 定义科学数据状态
class ScienceState(TypedDict):
    messages: Annotated[list[BaseMessage], lambda x, y: x + y]
    pdf_context: str      # 存储从 PDF 提取的文本片段
    extracted_data: dict  # 存储结构化的脂质数据 (H, L, T, pKa, TE)
    is_accurate: bool     # 审计员的判定结果
class LipidData(TypedDict):
    headgroup: str
    linker: str
    tail: str
    pKa: float
    size: float      # 新增：粒径 (nm)
    pdi: float       # 新增：分散系数
    te_luc: float
    is_qualified: bool # 新增：是否符合 6.6-7.0 等标准

# 2. 初始化引擎 (复用你之前的 DeepSeek Key)
llm = ChatOpenAI(
    model="deepseek-chat", 
    api_key="sk-5fb54fce53de4f21aa95a0a6d226af95", 
    base_url="https://api.deepseek.com"
)

# --- 节点 A: 提取员 (The Extractor) ---
def extractor_node(state: ScienceState):
    prompt = f"""你是一名生物信息学专家。
    任务：从文献中提取脂质体（Lipid）实验数据。
    
    【核心筛选标准】：
   1. Normalized luminescence intensity (归一化发光强度) > 1。
    2. Particle size (粒径) 在 100-150 nm 之间。

    【必须提取的字段及 JSON 示例】：
    [
      {{
        "SMILES": "...",
        "Headgroup": "H1",
        "Linker": "L1",
        "Tail": "T1",
        "pKa": 6.8,
        "size": 125.0, 
        "PDI": 0.15,
        "Norm_Luminescence": 1.5  # 这是新增的归一化强度字段
      }}
    ]

    【重要说明】：
    - 如果原文中没有 SMILES，请根据 H/L/T 编号推断或填写 "N/A"。
    - 仅提取实验实测值，忽略预测值。
    - 不要输出任何开头语或解释，仅输出 JSON。

    【原文片段】：
    {state['pdf_context'][:6000]} 
    """
    
    # 强制开启 JSON Mode 以获得最稳定的输出
    response = llm.invoke(
        [SystemMessage(content=prompt)],
        response_format={"type": "json_object"} # 显式告知 DeepSeek 只要 JSON
    )
    return {"messages": [response], "extracted_data": response.content}
# --- 节点 B: 审计员 (The Auditor) ---
def auditor_node(state: ScienceState):
    raw_content = state['extracted_data']
    try:
        data_list = json.loads(raw_content.replace("```json", "").replace("```", "").strip())
        if isinstance(data_list, dict): data_list = [data_list]
    except:
        return {"is_accurate": False, "is_qualified": False}

    qualified_results = []
    for item in data_list:
        # 获取新指标
        size_val = item.get('size', 0)
        norm_lum = item.get('Norm_Luminescence', 0)
        
        # 执行新标准：Size 100-150 & Intensity > 1
        size_ok = 100 <= size_val <= 150
        intensity_ok = norm_lum > 1
        
        if size_ok and intensity_ok:
            item["is_qualified"] = True
            qualified_results.append(item)
    
    return {
        "is_accurate": True, 
        "is_qualified": len(qualified_results) > 0,
        "extracted_data": data_list 
    }

# --- 3. 构建工作流图 ---
workflow = StateGraph(ScienceState)
workflow.add_node("extractor", extractor_node)
workflow.add_node("auditor", auditor_node)

workflow.set_entry_point("extractor")
workflow.add_edge("extractor", "auditor")

def check_loop(state):
    return END if state["is_accurate"] else "extractor"

workflow.add_conditional_edges("auditor", check_loop)
science_app = workflow.compile()

# --- 4. 辅助函数：解析 PDF ---
def load_pdf_text(path):
    doc = fitz.open(path)
    return "".join([page.get_text() for page in doc])

if __name__ == "__main__":
    pdf_path = "papers/AI设计递送mRNA的可电离脂质体NatureCommunication.pdf"
    if os.path.exists(pdf_path):
        content = load_pdf_text(pdf_path)
        print("🚀 开始从 Nature 论文中提取脂质体实验数据...")
        for event in science_app.stream({
  "Headgroup": "H14", 
  "Linker": "L4", 
  "Tail": "T11", 
  "pKa": 6.82, 
  "size": 85.3, 
  "PDI": 0.12, 
  "TE_Luc": 5900000
}):
            print(event)