
async function runAgents(){

    const message = document.getElementById("message").value;

    document.getElementById("output").innerHTML = "";

// ===============================
// FRONTEND INSTANT FIRST CARD
// ===============================
const output = document.getElementById("output");

const firstCard = document.createElement("div");
firstCard.className = "card step-card";

firstCard.innerHTML = `
    <div class="timeline">
        <div class="timeline-item">

            <div class="timeline-dot"></div>

            <div class="timeline-title">
                🧠 Understanding Symptoms
            </div>

            <div class="badge processing-badge">
                Processing
            </div>

            <div class="timeline-content">
                Analyzing patient symptoms and medical context...
            </div>

        </div>
    </div>
`;

output.appendChild(firstCard);

// ✅ IMPORTANT FIX
currentProcessingBadge = firstCard.querySelector(".processing-badge");



const response = await fetch("/chat_stream",{
    method:"POST",
    headers:{
        "Content-Type":"application/json"
    },
    body:JSON.stringify({
        message:message
    })
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

let buffer = "";

while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // SSE events are separated by double newline
    const events = buffer.split("\n\n");

    buffer = events.pop(); // keep incomplete chunk

    for (const event of events) {

        if (!event.startsWith("data:")) continue;

        const jsonStr = event.replace("data:", "").trim();

        if (!jsonStr) continue;

        try {
            const data = JSON.parse(jsonStr);
            renderCard(data);
        } catch (e) {
            console.error("Bad JSON:", jsonStr);
        }
    }
}

    document.getElementById("loading").innerHTML = "";
}

function markPreviousAsDone(){

    if(currentProcessingBadge){

        currentProcessingBadge.innerHTML = "Completed";

        currentProcessingBadge.style.background = "#dcfce7";

        currentProcessingBadge.style.color = "#166534";
    }
}

function renderCard(data){

    const output = document.getElementById("output");

    // =====================================
    // NORMAL STEP
    // =====================================

    if(data.type === "step"){

        markPreviousAsDone();

        const card = document.createElement("div");

        card.className = "card step-card";

        card.innerHTML = `

            <div class="timeline">

                <div class="timeline-item">

                    <div class="timeline-dot"></div>

                    <div class="timeline-title">
                        ${data.title}
                    </div>

                    <div class="badge processing-badge">
                        Processing
                    </div>

                    <div class="timeline-content">
                        ${marked.parse(data.content)}
                    </div>

                </div>

            </div>

        `;

        output.appendChild(card);

        currentProcessingBadge =
            card.querySelector(".processing-badge");
    }

    // =====================================
    // SPECIALISTS CARD
    // =====================================

    if(data.type === "specialists"){

        markPreviousAsDone();

        const card = document.createElement("div");

        card.className = "card";

        card.innerHTML = `

            <h2>
                ${data.title}
            </h2>

            <div class="badge"
                 style="
                    background:#dcfce7;
                    color:#166534;
                 ">
                Specialists Ready
            </div>

            <div class="timeline-content">
                ${data.content}
            </div>

        `;

        output.appendChild(card);
    }

    // =====================================
    // FINAL REPORT
    // =====================================

    if(data.type === "final"){

        markPreviousAsDone();

        const card = document.createElement("div");

        card.className = "card final-card";

        card.innerHTML = `

            <h2>
                👨‍⚕️ Medical Staff Final Report
            </h2>

            <div class="badge"
                style="
                    background:#dcfce7;
                    color:#166534;
                ">
                Completed
            </div>

            <div class="markdown">
                ${marked.parse(data.content)}
            </div>

        `;

        output.appendChild(card);

        // ✅ SHOW EXPORT BUTTON ONLY HERE
        document.getElementById("exportBtn").style.display = "inline-block";
    }
    // =====================================
    // AUTO SCROLL
    // =====================================

    window.scrollTo({
        top:document.body.scrollHeight,
        behavior:"smooth"
    });
}

function exportReport() {
    window.location.href = "/download_report";
}
