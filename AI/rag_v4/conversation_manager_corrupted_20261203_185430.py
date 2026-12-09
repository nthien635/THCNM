
cd D:\NetAI_AI

@'
from pathlib import Path
from datetime import datetime
import shutil
import re
import ast

path = Path("rag/conversation_manager.py")

code = path.read_text(encoding="utf-8-sig")

# 1. Fix indentation
code = re.sub(
    r"(?m)^ {8}def guided_answer\(self, question, state\):[ \t]*$",
    "    def guided_answer(self, question, state):",
    code
)

# 2. Restore missing import
if "from query_expansion import normalize" not in code:
    code = code.replace(
        "from network_output_parser import answer_ipconfig",
        "from query_expansion import normalize\n"
        "from network_output_parser import answer_ipconfig",
        1
    )

# 3. Check syntax before saving
compile(code, str(path), "exec")

tree = ast.parse(code)

manager = next(
    node for node in tree.body
    if isinstance(node, ast.ClassDef)
    and node.name == "ConversationManager"
)

assert any(
    isinstance(node, ast.FunctionDef)
    and node.name == "guided_answer"
    for node in manager.body
), "guided_answer is not a class method"

assert "from query_expansion import normalize" in code

# 4. Backup current file
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

backup = path.with_name(
    f"conversation_manager_before_fix_{stamp}.py"
)

shutil.copy2(path, backup)

# 5. Save corrected file
path.write_text(code, encoding="utf-8")

print("=" * 60)
print("BACKUP CREATED:", backup)
print("INDENTATION: FIXED")
print("NORMALIZE IMPORT: OK")
print("PYTHON SYNTAX: OK")
print("CONVERSATION MANAGER FIXED SUCCESSFULLY")
print("=" * 60)
'@ | .\.venv\Scripts\python.exe -
