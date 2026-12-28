from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent

# Directories
directories = [
    "data",
]

# Files and their initial contents
files = {
    "database.py": "",
    "mcp_server.py": "",
    "mcp_client.py": "",
    "agent.py": "",
    "app.py": "",

    "requirements.txt": """mcp
google-genai
gradio
python-dotenv
""",

    ".env": """GOOGLE_API_KEY=
""",

    ".gitignore": """.venv/
.env
__pycache__/
*.pyc
data/*.db
""",

    "README.md": """# ATM Fleet Management Assistant

An AI-powered ATM fleet management assistant using 
Gemini, LangGraph, MCP, SQLite and Gradio.
"""
}

# Create directories
for directory in directories:
    path = BASE_DIR / directory
    path.mkdir(parents=True, exist_ok=True)
    print(f"Directory ready: {directory}")

# Create files without overwriting existing files
for filename, content in files.items():
    path = BASE_DIR / filename

    if not path.exists():
        path.write_text(content, encoding="utf-8")
        print(f"Created: {filename}")
    else:
        print(f"Already exists: {filename}")

print("\nProject setup completed successfully!")