"""
code_generator.py
Dynamic GUI and Python Tool Generation Engine for JARVIS.
Built by Swayam Dhawale, Founder of Pulse of AI.
"""
import os
import re
import time
import subprocess
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None

def generate_and_run_code(prompt: str) -> str:
    """Generates a complete Python GUI script using Gemini, fixes syntax bugs, and executes it."""
    global client
    if client is None:
        key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if key:
            client = genai.Client(api_key=key)
        else:
            return "Google API key is not configured, sir. Please set GOOGLE_API_KEY in .env file."

    system_prompt = (
        f"User request: '{prompt}'. "
        "Write a complete, fully functional Python script that includes a clean Graphical User Interface (GUI) "
        "using Python's built-in 'tkinter' library. Make it look modern, clean, and properly sized. "
        "IMPORTANT: In tkinter geometry specs like root.geometry('450x650'), NEVER put spaces around the 'x' (e.g., use '450x650', not '450 x 650'). "
        "Return ONLY valid Python code enclosed in ```python and ``` without any extra text or markdown descriptions."
    )
    # Retry loop to gracefully handle temporary 503 high-demand server spikes
    response = None
    # Use fast reliable flash models
    models_to_try = ['gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-3.8-flash', 'gemini-flash-latest']
    for model_name in models_to_try:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=system_prompt,
                    config=types.GenerateContentConfig(temperature=0.2)
                )
                if response and response.text:
                    break
            except Exception:
                if attempt == 2 and model_name == models_to_try[-1]:
                    return "Failed to generate UI code due to high server demand, sir. Please try again."
                time.sleep(1.5)
        if response and response.text:
            break

    if not response or not response.text:
        return "Failed to receive generated code from the model, sir."

    try:
        code_text = response.text
        if "```python" in code_text:
            code_text = code_text.split("```python")[1].split("```")[0].strip()
        elif "```" in code_text:
            code_text = code_text.split("```")[1].split("```")[0].strip()

        # Fix any lingering spacing bugs in geometry specs (e.g. "450 x 650" -> "450x650")
        code_text = re.sub(r'(\d+)\s+x\s+(\d+)', r'\1x\2', code_text)

        os.makedirs("generated_tools", exist_ok=True)
        # Create unique or sanitized name
        safe_name = re.sub(r'[^a-zA-Z0-9_]', '_', prompt.lower())[:30].strip('_')
        tool_file_name = f"{safe_name}.py" if safe_name else "dynamic_gui_tool.py"
        file_path = os.path.join("generated_tools", tool_file_name)
        default_path = os.path.join("generated_tools", "dynamic_gui_tool.py")

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_text)
        with open(default_path, "w", encoding="utf-8") as f:
            f.write(code_text)

        subprocess.Popen(["python", file_path])
        return f"Successfully generated and launched GUI application for: {prompt}, sir."
    except Exception as e:
        return f"Failed to parse and execute UI code, sir: {str(e)}"

def open_generated_tool(tool_name: str) -> str:
    """Opens or re-runs a previously generated tool from generated_tools directory."""
    tools_dir = "generated_tools"
    if not os.path.exists(tools_dir):
        return f"No generated tools directory found, sir."

    query = tool_name.lower().replace(".py", "").strip()
    files = [f for f in os.listdir(tools_dir) if f.endswith(".py")]

    match_file = None
    for f in files:
        if query in f.lower() or f.lower().replace(".py", "") in query:
            match_file = f
            break

    if not match_file and files:
        match_file = files[0]

    if match_file:
        full_path = os.path.join(tools_dir, match_file)
        subprocess.Popen(["python", full_path])
        return f"Successfully launched saved tool '{match_file}', sir."
    else:
        return f"Could not find any saved tool matching '{tool_name}', sir."

