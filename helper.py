# ======================================================
# LANGGRAPH HOSPITAL MULTI-AGENT SYSTEM (OLLAMA VERSION)
# ======================================================

import time
import re
import json
import requests
from typing import TypedDict, List, Dict, Any

from langgraph.graph import StateGraph, END
import os
from datetime import datetime

# ======================================================
# OLLAMA CONFIG
# ======================================================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "gemma4-local"
NUM_TOKENS = 1280

print("✅ Using Ollama model:", MODEL_NAME)
MIN_FACTOR = int(NUM_TOKENS * 0.3)
MED_FACTOR = int(NUM_TOKENS * 0.4)
MAX_FACTOR = int(NUM_TOKENS * 0.5)

# ======================================================
# SYSTEM PROMPTS
# ======================================================

SYSTEM = {
        "gate": f"""
You are a hospital triage agent.

Task:
Identify ALL relevant medical specialties, including:
1. Directly indicated specialties
2. Indirectly related specialties (based on symptom clusters)

Rules:
- Think in SYSTEMS, not single symptoms
- Expand using differential diagnosis logic
- Return ONLY valid JSON array of specialties
- Do NOT repeat the same specialty more than once
- Do NOT exceed {MAX_FACTOR} tokens
""",
    "specialist": f"You are a senior medical specialist. Be structured and precise. Don't exceed {MIN_FACTOR}tokens.",
    "discussion": f"You are a medical panel. Compare opinions and resolve conflicts. Don't exceed {MIN_FACTOR}tokens.",
    "coordinator": f"You are chief physician. Produce final diagnosis. Don't exceed {MED_FACTOR}tokens.",
    "safety": f"You are a medical safety auditor. Detect hallucinations and risks. Don't exceed {MIN_FACTOR}tokens.",
    # ======================================================
# ADD THIS TO SYSTEM PROMPTS
# ======================================================

"synthesizer":
f"""
You are a compassionate senior physician speaking directly to the patient.

Your task:
- explain the likely condition clearly
- avoid causing unnecessary fear
- explain what symptoms may indicate
- summarize the important findings
- explain what the patient should do next
- mention emergency signs if needed
- use simple language
- remain medically accurate

DO NOT sound robotic.
DO NOT exaggerate danger.
DO NOT hide important medical concerns.

Structure:
1. Summary
2. Most Likely Explanation
3. Recommended Next Steps
4. Emergency Warning Signs

Don't exceed {MAX_FACTOR} tokens.
""",

"doctor_report":
f"""
You are a senior hospital documentation physician.

Create a concise but highly technical medical case summary for doctors.

The report must contain:

# Patient Case Summary
# Symptoms
# Specialist Opinions
# Clinical Reasoning
# Potential Diagnoses
# Recommended Tests
# Immediate Next Steps
# Red Flags
# Follow-up Recommendations

Write in professional clinical style.

Use markdown formatting.

Don't exceed {MAX_FACTOR} tokens.

"""
}

# ======================================================
# OLLAMA CALL
# ======================================================

def ask_llm(prompt, system_prompt):

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "stream": False,
        "options": {
            "temperature": 0.6,
            "top_p": 0.9,
            "num_predict": NUM_TOKENS,
            "num_gpu": -1,
            # "num_thread": 8
        }
    }

    try:
        r = requests.post(OLLAMA_URL, json=payload)
        r.raise_for_status()
        return r.json()["message"]["content"]

    except Exception as e:
        return f"ERROR calling Ollama: {str(e)}"

# ======================================================
# STATE
# ======================================================

class State(TypedDict):
    patient_question: str
    selected_specialties: Dict[str, Any]
    specialist_outputs: Dict[str, Any]
    discussion_output: str
    final_diagnosis: str
    patient_summary: str
    safety_output: str
    doctor_report: str
    doctor_report_path: str
    logs: List[Dict[str, Any]]

# ======================================================
# LOGGING
# ======================================================

def log(state, agent, event, content):

    if "logs" not in state:
        state["logs"] = []

    entry = {
        "time": time.strftime("%H:%M:%S"),
        "agent": agent,
        "event": event,
        "content": content
    }

    state["logs"].append(entry)

    print(f"\n[{entry['time']}] {agent} | {event}")
    print(content)
    print("-" * 80)

# ======================================================
# JSON EXTRACTION
# ======================================================

def extract_json(text):

    text = text.replace("```json", "").replace("```", "")

    try:
        return json.loads(text)
    except:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except:
            pass

    return None

# ======================================================
# GATE AGENT
# ======================================================

def gate(state: State):

    question = state["patient_question"]

    prompt = f"""
Patient case:
{question}

Return JSON:
{{
  "primary_specialties": [],
  "secondary_specialties": [],
  "urgency": "low|medium|high|emergency",
  "reasoning": ""
}}
"""

    raw = ask_llm(prompt, SYSTEM["gate"])

    print("\n=== RAW GATE OUTPUT ===\n", raw)

    parsed = extract_json(raw)

    if not parsed:
        parsed = {
            "primary_specialties": ["General Medicine"],
            "secondary_specialties": [],
            "urgency": "medium",
            "reasoning": "fallback"
        }

    state["selected_specialties"] = parsed

    print("\n=== PARSED ===\n", json.dumps(parsed, indent=2))

    return state

# ======================================================
# SPECIALIST AGENT
# ======================================================

def specialist(state, spec):

    prompt = f"""
Patient: {state['patient_question']}
Specialty: {spec}

Give:
- diagnosis
- reasoning
- tests
- risks
"""

    out = ask_llm(prompt, SYSTEM["specialist"])

    log(state, spec.upper(), "ANALYSIS", out)

    return out

# ======================================================
# SPECIALISTS RUNNER
# ======================================================

def specialists(state: State):

    parsed = state["selected_specialties"]

    specs = list(set(
        parsed.get("primary_specialties", []) +
        parsed.get("secondary_specialties", [])
    ))

    if not specs:
        specs = ["Diagnostics"]

    results = {}

    for s in specs:
        results[s] = specialist(state, s)

    state["specialist_outputs"] = results

    return state

# ======================================================
# DISCUSSION
# ======================================================

def discussion(state: State):

    merged = "\n\n".join(
        f"{k}:\n{v}" for k, v in state["specialist_outputs"].items()
    )

    out = ask_llm(merged, SYSTEM["discussion"])

    state["discussion_output"] = out

    log(state, "DISCUSSION", "ROUND", out)

    return state

# ======================================================
# COORDINATOR
# ======================================================

def coordinator(state: State):

    prompt = f"""
Patient:
{state['patient_question']}

SPECIALIST OUTPUTS:
{json.dumps(state['specialist_outputs'], indent=2)}

Discussion:
{state['discussion_output']}
"""

    out = ask_llm(prompt, SYSTEM["coordinator"])

    state["final_diagnosis"] = out

    log(state, "COORDINATOR", "FINAL", out)

    return state

# ======================================================
# SAFETY LAYER
# ======================================================

def safety(state: State):

    out = ask_llm(state["final_diagnosis"], SYSTEM["safety"])

    state["safety_output"] = out

    log(state, "SAFETY", "CHECK", out)

    return state


# ======================================================
# SYNTHESIZER AGENT
# ======================================================

def synthesizer(state: State):

    prompt = f"""
PATIENT QUESTION:
{state['patient_question']}

CHIEF PHYSICIAN REPORT:
{state['final_diagnosis']}

SAFETY AUDIT:
{state['safety_output']}

Create the final patient-facing explanation.
"""

    out = ask_llm(prompt, SYSTEM["synthesizer"])

    state["patient_summary"] = out

    log(state, "SYNTHESIZER", "PATIENT SUMMARY", out)

    return state

# ======================================================
# DOCTOR TECHNICAL REPORT AGENT
# ======================================================

def doctor_report_agent(state: State):

    prompt = f"""
PATIENT QUESTION:
{state['patient_question']}

SPECIALIST OUTPUTS:
{json.dumps(state['specialist_outputs'], indent=2)}

DISCUSSION:
{state['discussion_output']}

CHIEF PHYSICIAN:
{state['final_diagnosis']}

SAFETY AUDIT:
{state['safety_output']}
"""

    out = ask_llm(prompt, SYSTEM["doctor_report"])

    # ==================================================
    # CREATE REPORTS DIRECTORY
    # ==================================================

    os.makedirs("medical_reports", exist_ok=True)

    # ==================================================
    # FILE NAME
    # ==================================================

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    filename = f"medical_reports/case_report_{timestamp}.md"

    # ==================================================
    # SAVE MARKDOWN
    # ==================================================

    with open(filename, "w", encoding="utf-8") as f:
        f.write(out)

    state["doctor_report"] = out
    state["doctor_report_path"] = filename

    log(
        state,
        "DOCTOR_REPORT",
        "MARKDOWN_SAVED",
        filename
    )

    return state

# ======================================================
# GRAPH BUILD
# ======================================================

graph = StateGraph(State)

graph.add_node("gate", gate)
graph.add_node("specialists", specialists)
graph.add_node("discussion", discussion)
graph.add_node("coordinator", coordinator)
graph.add_node("safety", safety)
graph.add_node("synthesizer", synthesizer)
graph.add_node("doctor_report", doctor_report_agent)

graph.set_entry_point("gate")

graph.add_edge("gate", "specialists")
graph.add_edge("specialists", "discussion")
graph.add_edge("discussion", "coordinator")
graph.add_edge("coordinator", "safety")
graph.add_edge("safety", "doctor_report")
graph.add_edge("doctor_report", "synthesizer")
graph.add_edge("synthesizer", END)

app = graph.compile()