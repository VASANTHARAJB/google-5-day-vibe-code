import os
import json
import logging
import sys
import io
from typing import List, Dict, Optional
from datetime import datetime
from dotenv import load_dotenv
from google import genai
from google.genai import types
import colorama
from colorama import Fore, Style
import streamlit as st

# --- CONFIGURATION ---
load_dotenv()
colorama.init(autoreset=True)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("agent_trace.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("DailyPlanner")

# We look for GEMINI_API_KEY in the environment or in streamlit session state
gemini_key = os.getenv("GEMINI_API_KEY")

if "gemini_api_key" not in st.session_state:
    st.session_state["gemini_api_key"] = gemini_key if gemini_key else ""

# Setup Streamlit Sidebar for API Key input if not in env
st.sidebar.markdown("### 🔑 Configuration")
if not st.session_state["gemini_api_key"]:
    key_input = st.sidebar.text_input("Enter your Gemini API Key:", type="password", help="Get a key from Google AI Studio")
    if key_input:
        st.session_state["gemini_api_key"] = key_input
        st.rerun()
else:
    st.sidebar.success("✅ Gemini API Key Active")
    if st.sidebar.button("Reset API Key"):
        st.session_state["gemini_api_key"] = ""
        st.rerun()

# Initialize Client
client = None
if st.session_state["gemini_api_key"]:
    client = genai.Client(api_key=st.session_state["gemini_api_key"])

MODEL = os.getenv("MODEL_NAME", "gemini-2.5-flash")
st.sidebar.markdown(f"**Model:** `{MODEL}`")

# -----------------------------
# 1. SESSION & STATE MANAGEMENT
# -----------------------------
class SessionManager:
    SESSION_FILE = "session_state.json"

    def __init__(self):
        self.state = {
            "step": 0,
            "user_input": None,
            "tasks_raw": [],
            "tasks_prioritized": [],
            "schedule_calculated": {},
            "final_output": None
        }

    def save_state(self):
        try:
            with open(self.SESSION_FILE, 'w') as f:
                json.dump(self.state, f, indent=2)
        except Exception as e:
            logger.error(e)

    def load_state(self):
        if os.path.exists(self.SESSION_FILE):
            try:
                with open(self.SESSION_FILE, 'r') as f:
                    self.state = json.load(f)
                return True
            except:
                return False
        return False

    def clear_state(self):
        if os.path.exists(self.SESSION_FILE):
            try:
                os.remove(self.SESSION_FILE)
            except:
                pass
        self.state["step"] = 0
        self.state["tasks_raw"] = []
        self.state["tasks_prioritized"] = []
        self.state["schedule_calculated"] = {}
        self.state["final_output"] = None
        self.state["user_input"] = None

# ------------------------------------
# 2. TOOL: EXECUTE PYTHON SCHEDULE LOGIC
# ------------------------------------
def execute_python_logic(tasks_data: List[Dict]) -> Dict:
    if not client:
        st.error("Please configure your Gemini API Key in the sidebar.")
        st.stop()
        
    logger.info("Tool Triggered: Code Execution")
    prompt = f"""
    You are a Python Coder. I have a list of tasks: {json.dumps(tasks_data)}
    Write Python code that:
    1. Initializes schedule = {{'Morning': [], 'Afternoon': [], 'Evening': []}}
    2. Iterates through tasks.
    3. Appends tasks based on:
       High/Work -> Morning
       Medium/Chores -> Afternoon
       Low/Personal -> Evening
    4. Final variable MUST be named schedule.
    Return ONLY the raw python code. Do not include markdown code block formatting (like ```python).
    """

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt
        )
        code_str = response.text.replace("```python", "").replace("```", "").strip()

        logger.info(f"Generated python logic:\n{code_str}")
        local_scope = {"tasks": tasks_data}
        exec(code_str, {}, local_scope)
        return local_scope.get("schedule", {})
    except Exception as e:
        st.error(f"Error in python scheduling tool: {e}")
        logger.error(f"Error in python scheduling tool: {e}")
        st.stop()

# -----------------------------
# 3. AGENT CLASS
# -----------------------------
class Agent:
    def __init__(self, name: str, role_prompt: str):
        self.name = name
        self.role_prompt = role_prompt

    def process(self, content: str, output_format="text"):
        if not client:
            st.error("Please configure your Gemini API Key in the sidebar.")
            st.stop()
        
        logger.info(f"Agent Active: {self.name}")
        try:
            config = types.GenerateContentConfig(
                system_instruction=self.role_prompt,
                temperature=0.2,
                response_mime_type="application/json" if output_format == "json" else "text/plain"
            )
            response = client.models.generate_content(
                model=MODEL,
                contents=content,
                config=config
            )
            logger.info(f"Agent {self.name} finished.")
            return response.text
        except Exception as e:
            st.error(f"Error in {self.name} agent: {e}")
            logger.error(f"Error in {self.name} agent: {e}")
            st.stop()

# -----------------------------
# 4. STREAMLIT UI WORKFLOW
# -----------------------------
st.set_page_config(page_title="AI Daily Planner", layout="wide")

# --- CSS Inject ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .stApp {
        background: linear-gradient(135deg, #0d0f1a 0%, #151829 100%);
        color: #f1f3f9;
    }
    
    .main-header {
        background: linear-gradient(90deg, #a1c4fd 0%, #c2e9fb 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 2.8rem;
        margin-bottom: 0.2rem;
        text-align: center;
        padding-top: 1rem;
    }
    
    .subtitle {
        color: #8892b0;
        font-size: 1.1rem;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    .glass-card {
        background: rgba(255, 255, 255, 0.03);
        border-radius: 16px;
        padding: 24px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        backdrop-filter: blur(8px);
        margin-bottom: 20px;
    }
    
    .step-header {
        color: #a1c4fd;
        font-size: 1.3rem;
        font-weight: 600;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    
    .stButton > button {
        background: linear-gradient(90deg, #6a11cb 0%, #2575fc 100%) !important;
        color: white !important;
        border: none !important;
        padding: 0.6rem 2rem !important;
        border-radius: 50px !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        box-shadow: 0 4px 15px rgba(37, 117, 252, 0.3) !important;
        transition: all 0.3s ease !important;
        margin: 10px 0 !important;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(37, 117, 252, 0.5) !important;
    }
    
    .stTextArea textarea {
        background-color: rgba(0, 0, 0, 0.2) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        color: #f1f3f9 !important;
        border-radius: 12px !important;
    }
    
    .stTextArea textarea:focus {
        border-color: #2575fc !important;
        box-shadow: 0 0 0 1px #2575fc !important;
    }
    
    /* Expander styling */
    .streamlit-expanderHeader {
        background-color: rgba(255, 255, 255, 0.02) !important;
        border: 1px solid rgba(255, 255, 255, 0.05) !important;
        border-radius: 8px !important;
        color: #c2e9fb !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown('<div class="main-header">🧠 AI Daily Planner</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle">Multi-Agent Task Orchestrator powered by Google Gemini</div>', unsafe_allow_html=True)

# --- PROGRESS INDICATOR ---
def render_progress_bar(current_step):
    steps = [
        ("📝", "Input"),
        ("🔍", "Classifier"),
        ("⚡", "Prioritizer"),
        ("⚙️", "Scheduler"),
        ("✍️", "Writer")
    ]
    
    cols = st.columns(len(steps))
    for i, (emoji, name) in enumerate(steps):
        with cols[i]:
            is_active = current_step == i
            is_done = current_step > i
            
            if is_active:
                st.markdown(
                    f"""
                    <div style="text-align: center; padding: 10px; border-bottom: 3px solid #2575fc; font-weight: bold; color: #c2e9fb;">
                        <span style="font-size: 1.5rem;">{emoji}</span><br>{name}
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            elif is_done:
                st.markdown(
                    f"""
                    <div style="text-align: center; padding: 10px; border-bottom: 3px solid #4caf50; opacity: 0.7; color: #4caf50;">
                        <span style="font-size: 1.5rem;">✅</span><br>{name}
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"""
                    <div style="text-align: center; padding: 10px; border-bottom: 3px solid rgba(255, 255, 255, 0.1); opacity: 0.4; color: #888;">
                        <span style="font-size: 1.5rem;">{emoji}</span><br>{name}
                    </div>
                    """,
                    unsafe_allow_html=True
                )
    st.markdown("<br>", unsafe_allow_html=True)

session = SessionManager()
session.load_state()

render_progress_bar(min(session.state["step"], 4))

if not client:
    st.info("👈 Please configure your Gemini API Key in the sidebar to begin.")
    st.stop()

# Show prior inputs if they exist
if session.state["user_input"]:
    with st.expander("📝 Messy To-Do List (Original Input)", expanded=(session.state["step"] == 1)):
        st.write(session.state["user_input"])

if session.state["tasks_raw"]:
    with st.expander("🔍 Extracted Tasks (Classifier Agent)", expanded=(session.state["step"] == 2)):
        st.json(session.state["tasks_raw"])

if session.state["tasks_prioritized"]:
    with st.expander("⚡ Prioritized Tasks (Prioritizer Agent)", expanded=(session.state["step"] == 3)):
        st.json(session.state["tasks_prioritized"])

if session.state["schedule_calculated"]:
    with st.expander("⚙️ Generated Schedule (Python Scheduling Tool)", expanded=(session.state["step"] == 4)):
        st.json(session.state["schedule_calculated"])

# ---------- STEP 1 ----------
if session.state["step"] < 1:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>📝</span> Step 1: Enter your messy to-do list</div>', unsafe_allow_html=True)
    user_input = st.text_area("Write all your tasks here (e.g. pay bills, buy groceries, finish project report):", height=150)

    if st.button("Process Tasks"):
        if user_input.strip():
            session.state["user_input"] = user_input
            session.state["step"] = 1
            session.save_state()
            st.rerun()
        else:
            st.warning("Please enter some tasks before processing.")
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- STEP 2 ----------
elif session.state["step"] < 2:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>🔍</span> Step 2: Extracting Tasks...</div>', unsafe_allow_html=True)
    
    with st.spinner("Classifier Agent is parsing your inputs..."):
        classifier = Agent("Classifier",
            "Extract tasks from text. Return JSON: { 'tasks': [{'task': 'name', 'category': 'type'}] }"
        )
        raw_json = classifier.process(session.state["user_input"], output_format="json")
        try:
            session.state["tasks_raw"] = json.loads(raw_json)["tasks"]
            session.state["step"] = 2
            session.save_state()
            st.success("Tasks extracted successfully!")
            st.rerun()
        except Exception as e:
            st.error(f"Error parsing Classifier Agent output: {e}. Raw output: {raw_json}")
            if st.button("Retry"):
                st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- STEP 3 ----------
elif session.state["step"] < 3:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>⚡</span> Step 3: Prioritizing Tasks...</div>', unsafe_allow_html=True)
    
    with st.spinner("Prioritizer Agent is assessing task urgency..."):
        prioritizer = Agent("Prioritizer",
            "Assign priority (High, Medium, Low). Return JSON: { 'tasks': [{'task': 'name', 'priority': 'High/Medium/Low'}] }"
        )
        prio_json = prioritizer.process(json.dumps(session.state["tasks_raw"]), output_format="json")
        try:
            session.state["tasks_prioritized"] = json.loads(prio_json)["tasks"]
            session.state["step"] = 3
            session.save_state()
            st.success("Priorities assigned successfully!")
            st.rerun()
        except Exception as e:
            st.error(f"Error parsing Prioritizer Agent output: {e}. Raw output: {prio_json}")
            if st.button("Retry"):
                st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- STEP 4 ----------
elif session.state["step"] < 4:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>⚙️</span> Step 4: Auto-Scheduling with Python Tool...</div>', unsafe_allow_html=True)
    
    with st.spinner("Writing and executing custom python time-blocking code..."):
        schedule_result = execute_python_logic(session.state["tasks_prioritized"])
        session.state["schedule_calculated"] = schedule_result
        session.state["step"] = 4
        session.save_state()
        st.success("Schedule calculated successfully!")
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- STEP 5 ----------
elif session.state["step"] < 5:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>✍️</span> Step 5: Creating Final Daily Plan...</div>', unsafe_allow_html=True)
    
    with st.spinner("Writer Agent is crafting your plan..."):
        writer = Agent("Writer", "Convert JSON schedule to beautiful Markdown with emojis + a motivational quote.")
        final_md = writer.process(json.dumps(session.state["schedule_calculated"]))
        session.state["final_output"] = final_md
        session.state["step"] = 5
        session.save_state()
        st.success("Final plan is ready!")
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

# ---------- FINAL OUTPUT ----------
else:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.markdown('<div class="step-header"><span>🎉</span> Your AI-Generated Daily Plan</div>', unsafe_allow_html=True)
    st.markdown(session.state["final_output"])
    
    # Save output to file
    try:
        with open("DAILY_PLAN_OUTPUT.md", "w", encoding="utf-8") as f:
            f.write(session.state["final_output"])
    except Exception as e:
        logger.error(f"Error saving final output file: {e}")
        
    if st.button("Start Over"):
        session.clear_state()
        session.save_state()
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)
