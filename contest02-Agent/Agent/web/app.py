import streamlit as st
import os
import glob
import subprocess
import re
from PIL import Image

# 1. 页面级全局配置
st.set_page_config(
    page_title="智建中枢 - BIM自动化审查系统",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 2. 深度定制的高级 UI 样式
custom_css = """
<style>
    .stDeployButton {display:none;}
    .block-container {padding-top: 2rem;}
    .terminal-box {
        background-color: #0d1117;
        color: #c9d1d9;
        font-family: 'Consolas', 'Courier New', monospace;
        padding: 15px;
        border-radius: 8px;
        line-height: 1.5;
        height: 500px;
        overflow-y: auto;
        font-size: 13px;
        border: 1px solid #30363d;
        box-shadow: inset 0 0 10px rgba(0,0,0,0.8);
    }
    .metric-container {
        display: flex;
        justify-content: space-between;
        margin-bottom: 20px;
    }
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)


# 工具函数：清理终端输出的 ANSI 颜色控制符，保证网页端日志纯净
def clean_ansi(text):
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    return ansi_escape.sub('', text)


# 寻址配置
current_dir = os.path.dirname(os.path.abspath(__file__))
agent_dir = os.path.dirname(current_dir)
workflow_script = os.path.join(agent_dir, "main_workflow.py")
save_dir = os.path.join(agent_dir, "输出图表", "实验")



# 4. 主控台顶部
st.title("智建中枢：多智能体 BIM 审查决策控制台")
st.markdown("驱动建筑工程从人工识图向全链路 AI 自动审查演进的行业级解决方案。")
st.divider()



# 5. 使用选项卡 (Tabs) 提升应用专业度
tab_control, tab_report, tab_model = st.tabs(["中央控制台", "合规数据大屏", "三维 BIM 视口 (占位)"])

# 创建数据存放目录
data_dir = os.path.join(agent_dir, "data")
os.makedirs(data_dir, exist_ok=True)

with tab_control:
    col_input1, col_input2 = st.columns([1, 2])
    with col_input1:
        uploaded_file = st.file_uploader("载入结构化模型数据 (RVT/IFC)", type=["rvt", "ifc"])
        st.text_input("下发审查调度指令：", value="解析前端传入的IFC模型层高参数，基于抗震规范进行层间位移角验算。")
        start_btn = st.button("一键启动智能审查流", type="primary")

    with col_input2:
        st.markdown("**实时推理与执行日志**")
        log_placeholder = st.empty()
        log_placeholder.markdown("<div class='terminal-box'>等待任务调度...</div>", unsafe_allow_html=True)

    if start_btn:
        if uploaded_file is None:
            st.error("请先上传 IFC 模型文件！")
        else:
            # 1. 将前端上传的模型存入本地 data 目录
            ifc_file_path = os.path.join(data_dir, uploaded_file.name)
            with open(ifc_file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            log_text = f"[System] 模型已接收，路径：{ifc_file_path}<br>[System] 收到执行指令，正在唤醒底座大模型与执行器...<br>"
            log_placeholder.markdown(f"<div class='terminal-box'>{log_text}</div>", unsafe_allow_html=True)

            try:
                # 2. 环境变量中注入 IFC 文件路径
                custom_env = os.environ.copy()
                custom_env["PYTHONIOENCODING"] = "utf-8"
                custom_env["IFC_FILE_PATH"] = ifc_file_path  # 核心新增：向 Agent 传递文件路径

                process = subprocess.Popen(
                    ["python", workflow_script],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    cwd=agent_dir,
                    env=custom_env
                )

                for line in iter(process.stdout.readline, ''):
                    clean_line = clean_ansi(line).strip()
                    if clean_line:
                        log_text += f"{clean_line}<br>"
                        log_placeholder.markdown(f"<div class='terminal-box'>{log_text}</div>", unsafe_allow_html=True)

                process.stdout.close()
                process.wait()

                log_text += "<br>[System] 全链路审查已闭环，成果已落盘。请切换至“合规数据大屏”查看。<br>"
                log_placeholder.markdown(f"<div class='terminal-box'>{log_text}</div>", unsafe_allow_html=True)
                st.toast("智能审查流执行完毕！")

            except Exception as e:
                st.error(f"执行后端脚本时发生异常：{e}")



with tab_report:
    st.header("工程数据资产分析看板")

    if not os.path.exists(save_dir):
        st.warning("暂未发现数据目录，请先在中央控制台启动审查流程。")
    else:
        text_files = glob.glob(os.path.join(save_dir, "drift_report_*.txt"))
        img_files = glob.glob(os.path.join(save_dir, "drift_ratio_*.png"))

        if text_files and img_files:
            latest_txt = max(text_files, key=os.path.getctime)
            latest_img = max(img_files, key=os.path.getctime)

            col_m1, col_m2, col_m3 = st.columns(3)
            col_m1.metric(label="当前处理模式", value="动态自适应提取", delta="IFC 参数流")
            col_m2.metric(label="规范控制红线", value="1 / 550", delta="0.001818", delta_color="off")
            col_m3.metric(label="系统综合判定", value="检出超标项", delta="需结构优化", delta_color="inverse")

            st.divider()

            # 提取当前 drift_report 的实验序号，确保读取匹配的优化建议
            basename = os.path.basename(latest_txt)
            idx_str = basename.replace("drift_report_", "").replace(".txt", "")
            expected_opt_file = os.path.join(save_dir, f"optimize_report_{idx_str}.txt")

            st.subheader("AI 结构专家优化建议")
            if os.path.exists(expected_opt_file):
                with open(expected_opt_file, 'r', encoding='utf-8') as f:
                    opt_content = f.read()

                # 根据文本内容动态调整 UI 框的颜色状态
                if "无需" in opt_content or "符合" in opt_content:
                    st.success(opt_content)
                else:
                    st.warning(opt_content)
            else:
                st.info("当前批次未生成专项优化报告。")

            st.divider()

            col_r1, col_r2 = st.columns([2, 3])
            with col_r1:
                st.subheader("大模型深度审查报告")
                with open(latest_txt, 'r', encoding='utf-8') as f:
                    report_content = f.read()
                st.code(report_content, language="markdown")
                st.caption(f"当前读取源：{os.path.basename(latest_txt)}")

            with col_r2:
                st.subheader("智能验算折线图")
                img = Image.open(latest_img)
                # 移除 use_container_width
                st.image(img)
                st.caption(f"当前读取源：{os.path.basename(latest_img)}")
        else:
            st.info("数据目录中暂无报告，请点击启动按钮生成。")

# 修改 app.py 的第3部分侧边栏状态
with st.sidebar:
    st.header("系统底层微服务状态")
    st.info("[在线] 智能体 A：规范解析引擎 (Reader)")
    st.info("[在线] 智能体 B：算法生成中枢 (Coder)")
    st.info("[在线] 智能体 C：沙盒验证容器 (Debugger)")
    st.success("[在线] 智能体 D：AIGC结构优化 (Optimizer)") # 新增优化引擎节点
    st.info("[在线] 智能体 E：数据可视化网关 (Presenter)")
    st.divider()
    st.markdown("系统版本：V 3.0 (算法精英赛架构)")
    st.markdown("运行环境：Python / AutoGen / 本地沙盒")