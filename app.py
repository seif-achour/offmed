from flask import Flask, render_template, request, Response, send_from_directory, send_file
from helper import gate, specialist, discussion, coordinator, safety, synthesizer, doctor_report_agent

import json
import time
import os

import markdown


flask_app = Flask(__name__)


# =========================================
# HOME
# =========================================

@flask_app.route("/")
def home():
    return render_template("index.html")

# =========================================
# STREAM CHAT
# =========================================

@flask_app.route("/chat_stream", methods=["POST"])
def chat_stream():

    start_time = time.time()  

    data = request.get_json()

    question = data.get("message", "")

    state = {
        "patient_question": question,
        "selected_specialties": [],
        "specialist_outputs": {},
        "discussion_output": "",
        "final_diagnosis": "",
        "logs": []
    }

    def send(obj):
        return "data: {}\n\n".format(json.dumps(obj))

    def generate():
        # =========================================
        # GATE
        # =========================================

        yield send({
            "type": "skip",
            "title": "🧠 Understanding Symptoms",
            "content": "Analyzing patient symptoms and medical context..."
        })


        state_updated = gate(state)


        # =========================================
        # SPECIALISTS
        # =========================================

        parsed = state_updated["selected_specialties"]

        all_specs = list(dict.fromkeys(
            parsed["primary_specialties"] +
            parsed["secondary_specialties"]
        ))

        # =========================================
        # SHOW SELECTED SPECIALISTS CARD
        # =========================================

        urgency = parsed.get("urgency", "unknown")

        specialists_html = f"""
        <div class="specialists-grid">
            {
                "".join([
                    f'''
                    <div class="spec-pill">
                        🩺 {spec}
                    </div>
                    '''
                    for spec in all_specs
                ])
            }
        </div>
        """

        yield send({
            "type": "specialists",
            "title": "🎯 Selected Specialists",
            "content": specialists_html
        })

        # =========================================
        # RUN SPECIALISTS
        # =========================================

        results = {}

        for spec in all_specs:

            yield send({
                "type": "step",
                "title": f"🩺 {spec} Specialist",
                "content": f"{spec} specialist is reviewing symptoms, validating findings, and preparing clinical reasoning..."
            })

            result = specialist(state_updated, spec)

            results[spec] = result

        state_updated["specialist_outputs"] = results

        # =========================================
        # DISCUSSION
        # =========================================

        yield send({
            "type": "step",
            "title": "💬 Clinical Discussion Board",
            "content": "Comparing specialist opinions and validating findings..."
        })

        state_updated = discussion(state_updated)


        # =========================================
        # COORDINATOR
        # =========================================

        yield send({
            "type": "step",
            "title": "👨‍⚕️ Chief Physician Review",
            "content": "Generating final diagnosis and recommendations..."
        })

        state_updated = coordinator(state_updated)

        # =========================================
        # SAFETY
        # =========================================

        yield send({
            "type": "step",
            "title": "🛡️ Medical Safety Audit",
            "content": "Running hallucination and safety verification checks..."
        })

        state_updated = safety(state_updated)
        # =========================================
        # DOCTOR REPORT
        # =========================================
        yield send({
            "type": "step",
            "title": "📄 Technical Doctor Report",
            "content": "Generating clinical markdown report for medical staff..."
        })

        state_updated = doctor_report_agent(state_updated)

        # =========================================
        # SYNTHESIZER
        # =========================================

        yield send({
            "type": "step",
            "title": "🧾 Final Patient Summary",
            "content": "Preparing patient-friendly explanation and next steps..."
        })

        state_updated = synthesizer(state_updated)

        # =========================================
        # FINAL
        # =========================================

        yield send({
            "type": "final",
            "content": state_updated["patient_summary"]
        })

        end_time = time.time()
        execution_time = end_time - start_time

        print(f"\n✅ API execution completed in {execution_time:.2f} seconds\n")

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )




import os
import markdown

from flask import send_file
from xhtml2pdf import pisa

@flask_app.route("/download_report", methods=["GET"])
def download_report():

    folder = "medical_reports"

    files = sorted(
        [f for f in os.listdir(folder) if f.endswith(".md")],
        reverse=True
    )

    if not files:
        return "No reports found", 404

    latest_file = files[0]

    md_path = os.path.join(folder, latest_file)
    pdf_path = md_path.replace(".md", ".pdf")

    # Read markdown
    with open(md_path, "r", encoding="utf-8") as f:
        md_content = f.read()

    # Convert markdown -> HTML
    html_body = markdown.markdown(
        md_content,
        extensions=["extra", "tables"]
    )

    # Full HTML template
    html = f"""
    <html>
    <head>
        <meta charset="utf-8">

        <style>

            * {{
                margin:0;
                padding:0;
                box-sizing:border-box;
            }}

            body {{
                background:linear-gradient(
                    135deg,
                    #f0fdf4,
                    #eff6ff
                );

                color:#1e293b;
                font-family:"Segoe UI",sans-serif;

                padding:40px;

                font-size:18px;
                line-height:1.8;
            }}

            /* =========================
            TOP HEADER
            ========================= */

            .topbar {{
                width:100%;
                height:90px;

                display:flex;
                align-items:center;

                background:linear-gradient(
                    135deg,
                    #025b53,
                    #0891b2
                );

                border-radius:22px;

                padding:0 30px;

                margin-bottom:40px;

                box-shadow:0 8px 24px rgba(15,118,110,.18);
            }}

            .topbar-logo {{
                width:62px;
                height:62px;

                background:white;

                border-radius:50%;

                overflow:hidden;

                display:flex;
                align-items:center;
                justify-content:center;

                box-shadow:0 4px 12px rgba(0,0,0,.12);
            }}

            .topbar-logo img {{
                width:90%;
                height:90%;
                object-fit:cover;
            }}

            .topbar-title {{
                color:white;
                font-size:28px;
                font-weight:700;

                margin-left:20px;
            }}

            /* =========================
            MAIN REPORT CARD
            ========================= */

            .report-card {{
                background:rgba(255,255,255,0.96);

                border-radius:26px;

                padding:40px;

                border:1px solid #dbeafe;

                box-shadow:0 10px 35px rgba(15,23,42,.08);
            }}

            h1 {{
                color:#0369a1;
                font-size:34px;

                margin-bottom:24px;

                border-bottom:2px solid #dbeafe;

                padding-bottom:14px;
            }}

            h2 {{
                color:#0f766e;
                font-size:26px;

                margin-top:28px;
                margin-bottom:14px;
            }}

            h3 {{
                color:#0891b2;
                font-size:22px;

                margin-top:22px;
                margin-bottom:10px;
            }}

            p {{
                margin-bottom:16px;

                color:#334155;

                font-size:18px;
            }}

            strong {{
                color:#0f172a;
            }}

            ul {{
                margin-left:24px;
                margin-top:10px;
                margin-bottom:16px;
            }}

            li {{
                margin-bottom:10px;

                color:#475569;
            }}

            code {{
                background:#e0f2fe;

                padding:4px 8px;

                border-radius:6px;

                color:#0369a1;
            }}

            table {{
                width:100%;

                border-collapse:collapse;

                margin-top:20px;
                margin-bottom:20px;

                background:white;
            }}

            th {{
                background:#dbeafe;

                color:#0369a1;

                padding:14px;

                border:1px solid #bfdbfe;
            }}

            td {{
                padding:14px;

                border:1px solid #dbeafe;

                color:#334155;
            }}

            .footer {{
                margin-top:40px;

                text-align:center;

                color:#64748b;

                font-size:14px;
            }}

        </style>
    </head>

    <body>

        <!-- TOP HEADER -->
        <div class="topbar">

            <div class="topbar-logo">
                <img src="logo.png">
            </div>

            <div class="topbar-title">
                Medical AI Diagnostic Report
            </div>

        </div>

        <!-- REPORT -->
        <div class="report-card">

            {html_body}

            <div class="footer">
                Generated by Medical AI Assistant
            </div>

        </div>

    </body>
    </html>
    """

    # Generate PDF
    with open(pdf_path, "wb") as pdf_file:
        pisa.CreatePDF(html, dest=pdf_file)

    return send_file(
        pdf_path,
        as_attachment=True,
        download_name=os.path.basename(pdf_path)
    )
# =========================================
# RUN
# =========================================

if __name__ == "__main__":
    flask_app.run(
        debug=True,
        threaded=True
    )