import os
import glob


def get_incremental_filepath(base_name, extension):
    """
    通用逻辑：提取公共的自增序列路径生成方法。
    自动寻址到 Agent 目录下的 "输出图表/实验" 文件夹，并返回递增编号的绝对路径。
    """
    # 1. 精准定位路径：当前文件是 utils/file_manager.py
    current_file_path = os.path.abspath(__file__)
    utils_dir = os.path.dirname(current_file_path)
    # 获取上级目录 (Agent)
    agent_dir = os.path.dirname(utils_dir)

    # 2. 设置保存路径为 Agent/输出图表/实验
    save_dir = os.path.join(agent_dir, "输出图表", "实验")

    # 3. 确保目录存在
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)

    # 4. 查找该目录下所有同前缀的文件
    search_pattern = os.path.join(save_dir, f"{base_name}_*{extension}")
    existing_files = glob.glob(search_pattern)

    max_num = 0
    # 5. 遍历匹配到的文件，提取最大的数字编号
    for file_path in existing_files:
        filename = os.path.basename(file_path)
        try:
            # 剥离前缀和扩展名，提取纯数字
            num_str = filename.replace(f"{base_name}_", "").replace(extension, "")
            num = int(num_str)
            if num > max_num:
                max_num = num
        except ValueError:
            # 遇到无法解析为数字的文件名（如残留的错误命名），直接跳过
            continue

    # 6. 生成下一个自增数字和完整路径
    next_num = max_num + 1
    new_filename = f"{base_name}_{next_num}{extension}"
    return os.path.join(save_dir, new_filename)


def save_incremental_plot(plt_instance, base_name="structural_chart", extension=".png"):
    """
    保存递增命名的图表文件
    """
    save_path = get_incremental_filepath(base_name, extension)
    # 使用 bbox_inches='tight' 防止图表边缘标签被裁切
    plt_instance.savefig(save_path, bbox_inches='tight')
    return save_path


def save_incremental_text(content, base_name="structural_report", extension=".txt"):
    """
    保存递增命名的文本审查报告
    """
    save_path = get_incremental_filepath(base_name, extension)
    # 指定 utf-8 编码，防止中文报告保存后出现乱码
    with open(save_path, 'w', encoding='utf-8') as f:
        f.write(content)
    return save_path