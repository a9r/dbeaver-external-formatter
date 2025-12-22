# SQL Formatter

自用 SQL 格式化工具，用于在 DBeaver 中格式化 SQL 语句。

## 功能特性

- 自动格式化 SQL 语句，提升可读性
- 支持常见 SQL 关键字（SELECT、FROM、WHERE、JOIN 等）
- 智能处理子查询和括号嵌套
- 支持注释保留
- 支持字符串字面量处理
- 自动换行和缩进

## 环境要求

- Python 3.x

## DBeaver 配置方法

### 1. 配置格式化器

1. 打开 DBeaver：`窗口` → `首选项`（Windows/Linux）或 `DBeaver` → `首选项`（macOS）
2. 导航到：`SQL编辑器` → `格式化`（Formatting）
3. 在 **Formatter** 下拉菜单中选择 `External formatter`（外部格式化器）
4. 配置如下：

   **Command line**（命令行）：
   ```
   python path/to/sql_formatter.py ${file}
   ```
   （将 `path/to` 替换为你的实际路径，例如：`python C:/sql_formatter.py ${file}`）
   
   **Use temp file**（使用临时文件）：✓ 勾选
   
   **Format active query only**（仅格式化活动查询）：根据需要勾选
   
   **Exec timeout**（执行超时）：`2000`（毫秒，可根据需要调整）

### 2. 使用方式

1. 在 SQL 编辑器中编写或粘贴 SQL 语句
2. 选中需要格式化的 SQL 代码（或全选）
3. 使用快捷键 `Ctrl+Shift+F`（Windows/Linux）或 `Cmd+Shift+F`（macOS）
   或右键菜单 → `格式化 SQL`（Format SQL）
4. 格式化后的 SQL 将替换选中内容

## 注意事项

- 本工具为自用项目，可能不适用于所有 SQL 方言
- 建议在使用前备份重要 SQL 代码
- 格式化结果可能因 SQL 复杂度而异

## 许可证

自用项目，仅供个人使用。
