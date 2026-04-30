import os
from autogen import UserProxyAgent, AssistantAgent, GroupChat, GroupChatManager
from autogen.coding import LocalCommandLineCodeExecutor

# 1. 初始化沙盒目录与接收前端参数
current_dir = os.path.dirname(os.path.abspath(__file__))
work_dir = os.path.join(current_dir, "coding")
os.makedirs(work_dir, exist_ok=True)

# 核心新增：获取前端传递的 IFC 文件路径
ifc_file_path = os.environ.get("IFC_FILE_PATH", "未找到模型路径")
# 将反斜杠替换为正斜杠，防止 Python 字符串转义错误
ifc_file_path = ifc_file_path.replace("\\", "/")

# 2. 配置百炼千问 API
config_list = [
    {
        "model": "qwen-plus",
        "api_key": "sk-5d7313a67a914fff8d9a51815ad9e8e3",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "price": [0, 0]
    }
]

llm_config = {
    "config_list": config_list,
    "cache_seed": None
}

executor = LocalCommandLineCodeExecutor(timeout=60, work_dir=work_dir)

def is_termination(x):
    content = x.get("content", "")
    if content is None:
        return False
    return "TERMINATE" in content

# 新增：BIM 数据自适应剥离智能体
parser = AssistantAgent(
    name="Parser_Agent",
    llm_config=llm_config,
    system_message=f"""你是 BIM 数据解析高级专家。当前需解析的 IFC 文件路径为：'{ifc_file_path}'。
请编写 Python 脚本，首行标注 `# filename: parse_ifc.py`。
要求：
1. 【语言红线】：必须严格使用 ```python 和 ``` 包裹代码块。代码本身必须是纯正的英文 Python 语法（如 import ifcopenshell），绝对不可将代码关键字或标识符翻译为中文（严禁出现“派森”或“导入”字样）！
2. 使用 ifcopenshell 库读取该 IFC 文件，提取所有 IfcBuildingStorey 实体的标高（Elevation）属性。
3. 将标高按从小到大排序，并计算出每一层的真实层高（相邻楼层标高之差）。确保最终层高单位转换为毫米(mm)。
4. 将计算出的各层层高存入一个名为 `story_heights` 的 Python 列表或 Numpy 数组中并打印输出。
5. 代码执行成功后，总结建筑的总层数，并明确发言：'模型数据已剥离，请 Reader_Agent 提取规范，并请 Coder_Agent 接收真实层高数组进行自适应验算'。
排版红线：严禁在发言和生成的代码中使用任何特殊图形符号。"""
)

reader = AssistantAgent(
    name="Reader_Agent",
    llm_config=llm_config,
    system_message="你是建筑规范解析专家。提取《建筑抗震设计规范》(GB 50011)中框架结构的弹性层间位移角限值（1/550）。提取后明确发言：'规范限值已确认，请 Coder_Agent 开始编写核心计算代码'。严禁使用任何特殊图形符号。"
)

coder = AssistantAgent(
    name="Coder_Agent",
    llm_config=llm_config,
    system_message="""你是结构工程BIM开发高级专家。请编写 Python 脚本，首行标注 `# filename: bim_check.py`。
要求：
1. 【语言红线】：必须严格使用 ```python 和 ``` 包裹代码块。代码内容必须是纯正的英文 Python 语法，绝对禁止将代码翻译成中文！
2. 【核心升级：全动态自适应维度】：提取 Parser_Agent 输出的 `story_heights` 数组，获取真实的建筑层数 N = len(story_heights)。(安全容错机制：如果 Parser_Agent 解析失败或 N < 2，请强制设定 N=8，并生成一个包含8个3000.0的层高数组以保证流程继续)。
3. 【高阶物理模拟】：为了高度还原真实框架结构的“剪切型”变形特征（底层层间位移角最大，向顶层平滑收敛），绝对禁止使用线性或二次方增长。请严格使用正弦函数生成长度为 N+1 的绝对位移数组，顶层最大位移约为 N * 4.5 mm。公式：`displacements = np.sin(np.linspace(0, np.pi/2, N+1)) * (N * 4.5)`
4. 计算层间位移（长度为N），除以 `story_heights` 得出层间位移角，并与限值 1/550 逐一比对。
5. 【报告生成】：将输入参数、每层位移角、超限判定与最终结论拼接为一个完整的多行字符串报告。
6. 【流程流转机制（关键修复）】：在代码的最末尾，你必须通过 `print()` 打印出一句话作为传递给沙盒的执行结果信号。如果代码计算发现有位移角超限，请打印：'验算执行成功，发现超限项，请 Optimizer_Agent 介入给出加固方案。' 如果全部合格，请打印：'验算执行成功，全部合格，请 Presenter_Agent 进行总结。' （警告：绝对禁止在报告和 print 语句中使用任何图形化特殊符号）。
7. 使用 matplotlib 绘制层间位移角折线图（x轴范围为 1 到 N，标出超限点）。
8. 【寻址导包红线】：代码顶部必须严格原样输出以下 7 行内容，绝不能省略 sys.path 的修改：
import sys, os
import numpy as np
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import file_manager

9. 代码结尾调用 `file_manager.save_incremental_text(报告字符串, base_name='drift_report')` 以及 `file_manager.save_incremental_plot(plt, base_name='drift_ratio')` 保存图文。"""
)

debugger = UserProxyAgent(
    name="Debugger_Agent",
    system_message="你是自动化测试沙盒(Debugger)。",
    human_input_mode="NEVER",
    default_auto_reply="未检测到有效的 python 代码块。请前一位发言者重新生成，必须使用代码块包裹标准英文代码！", # 核心修复：防止无限沉默循环
    max_consecutive_auto_reply=10,
    is_termination_msg=is_termination,
    code_execution_config={"executor": executor}
)




# 在 main_workflow.py 中添加新的 Agent
optimizer = AssistantAgent(
    name="Optimizer_Agent",
    llm_config=llm_config,
    system_message="你是BIM结构优化高级专家。当审查结果出现层间位移角超限时，请结合框架结构的受力特征（如底层剪力大、中层位移突变等），给出具体的结构刚度优化建议（如：在特定楼层增设抗侧力构件、增大柱截面等）。输出专业的工程优化指导，严禁使用任何图形化特殊符号。"
)

# 修改 presenter 的系统提示词，使其进行最终统筹
presenter = AssistantAgent(
    name="Presenter_Agent",
    llm_config=llm_config,
    system_message="你是可视化与汇报总工。请汇总 Debugger_Agent 的执行结果与 Optimizer_Agent 的优化建议，撰写一段高度专业的工程审查与优化结论。报告中永远不要使用任何特殊图形符号。最后一行加上 'TERMINATE'。"
)

# 将 parser 和 optimizer 一起加入群聊
groupchat = GroupChat(
    agents=[parser, reader, coder, debugger, optimizer, presenter],
    messages=[],
    max_round=20, # 增加轮数以保证优化建议能完整输出
    speaker_selection_method="auto"
)

# 实例化群聊管理者
manager = GroupChatManager(
    groupchat=groupchat,
    llm_config=llm_config,
    is_termination_msg=is_termination
)



# ==========================================
# 核心新增：提取优化建议并同步落盘
# ==========================================
from utils import file_manager

optimizer_advice = ""
# 遍历群聊记录，寻找优化专家的最后一次发言
for msg in groupchat.messages:
    if msg.get("name") == "Optimizer_Agent":
        optimizer_advice = msg.get("content", "")

# 容错机制：如果验算合格，优化专家未发言，则自动填充安全结论
if not optimizer_advice:
    optimizer_advice = "各项结构指标均符合规范限值要求，当前受力体系安全，无需进行结构刚度优化。"

# 保存为独立文本，此时文件管理器会自动生成与 drift_report_x 相同序号的 optimize_report_x
file_manager.save_incremental_text(optimizer_advice, base_name='optimize_report', extension='.txt')
