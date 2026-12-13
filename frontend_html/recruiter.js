const API_BASE_URL = window.location.origin;

let globalSessions = [];
let isLoginMode = true;

document.addEventListener("DOMContentLoaded", () => {
  const token = localStorage.getItem("hirepilot_token");
  if (token) {
    document.getElementById("auth-modal").classList.add("hidden");
    document.getElementById("main-dashboard").classList.remove("hidden");
    document.getElementById("logout-btn").classList.remove("hidden");
    fetchSessions();
  } else {
    // Show auth modal
  }
});

function toggleAuthMode() {
  isLoginMode = !isLoginMode;
  document.getElementById("auth-title").innerText = isLoginMode ? "Recruiter Login" : "Create Account";
  document.getElementById("auth-subtitle").innerText = isLoginMode ? "Sign in to manage your interviews." : "Register to start interviewing.";
  document.getElementById("auth-submit-btn").innerText = isLoginMode ? "Login" : "Register";
  document.getElementById("auth-toggle-link").innerText = isLoginMode ? "Need an account? Register" : "Already have an account? Login";
}

document.getElementById("auth-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = document.getElementById("auth-email").value;
  const password = document.getElementById("auth-password").value;
  const btn = document.getElementById("auth-submit-btn");
  
  btn.disabled = true;
  btn.innerText = "Processing...";
  
  try {
    const endpoint = isLoginMode ? "/auth/login" : "/auth/register";
    const res = await fetch(API_BASE_URL + endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Authentication failed");
    }
    
    const data = await res.json();
    localStorage.setItem("hirepilot_token", data.access_token);
    
    document.getElementById("auth-modal").classList.add("hidden");
    document.getElementById("main-dashboard").classList.remove("hidden");
    document.getElementById("logout-btn").classList.remove("hidden");
    fetchSessions();
    
  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.innerText = isLoginMode ? "Login" : "Register";
  }
});

function logout() {
  localStorage.removeItem("hirepilot_token");
  location.reload();
}

function getAuthHeaders() {
  const token = localStorage.getItem("hirepilot_token");
  return {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${token}`
  };
}

async function fetchSessions() {
  const tbody = document.getElementById("sessions-body");
  tbody.innerHTML = `<tr><td colspan="6" class="text-center">Loading...</td></tr>`;
  
  try {
    const res = await fetch(API_BASE_URL + "/recruiter/sessions", {
      headers: getAuthHeaders()
    });
    if (res.status === 401) {
      logout();
      return;
    }
    if (!res.ok) throw new Error("Failed to fetch");
    
    globalSessions = await res.json();
    
    tbody.innerHTML = "";
    if (globalSessions.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center">No sessions found.</td></tr>`;
      return;
    }
    
    globalSessions.forEach(session => {
      const tr = document.createElement("tr");
      
      const trustIndicator = typeof session.trust_score === "number" ? session.trust_score + "%" : "Unavailable";
      
      tr.insertCell().textContent = session.role_name || "N/A";
      tr.insertCell().textContent = session.email || "N/A";
      const badge = document.createElement("span");
      badge.className = session.status === "COMPLETED" ? "badge badge-blue" : "badge badge-yellow";
      badge.textContent = session.status;
      tr.insertCell().appendChild(badge);
      tr.insertCell().textContent = session.final_score || "N/A";
      const indicator = tr.insertCell();
      indicator.title = "Review monitoring observations in context before drawing conclusions.";
      indicator.textContent = trustIndicator;
      const transcript = tr.insertCell();
      if (Array.isArray(session.transcript)) {
        const button = document.createElement("button");
        button.className = "btn";
        button.textContent = "View";
        button.addEventListener("click", () => viewTranscript(session.session_id));
        transcript.appendChild(button);
      } else {
        transcript.textContent = "-";
      }
      tbody.appendChild(tr);
    });
  } catch (err) {
    console.error(err);
    tbody.innerHTML = `<tr><td colspan="6" class="text-center" style="color:var(--danger)">Error loading data</td></tr>`;
  }
}

document.getElementById("invite-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  
  const role = document.getElementById("role-name").value;
  const jd = document.getElementById("jd").value;
  const emails = document.getElementById("emails").value;
  const btn = e.target.querySelector("button");
  
  const originalText = btn.innerText;
  btn.innerText = "Generating...";
  btn.disabled = true;
  
  try {
    const res = await fetch(API_BASE_URL + "/recruiter/sessions", {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        role_name: role,
        job_description: jd,
        candidate_emails: emails.split(",").map(e => e.trim()).filter(e => e)
      })
    });
    
    if (res.status === 401) {
      logout();
      return;
    }
    
    if (!res.ok) {
      const err = await res.json();
      alert("Error: " + (err.detail || "Unknown error"));
      return;
    }
    
    const sessions = await res.json();
    
    const linksContainer = document.getElementById("links-container");
    const linksBody = document.getElementById("links-body");
    linksBody.innerHTML = "";
    
    sessions.forEach(s => {
      const link = new URL("/candidate.html", window.location.origin);
      link.searchParams.set("token", s.session_id);
      const tr = document.createElement("tr");
      tr.insertCell().textContent = s.email;
      const input = document.createElement("input");
      input.type = "text";
      input.value = link.href;
      input.readOnly = true;
      input.addEventListener("click", () => input.select());
      tr.insertCell().appendChild(input);
      linksBody.appendChild(tr);
    });
    
    linksContainer.classList.remove("hidden");
    fetchSessions(); // refresh background table
    
  } catch (err) {
    alert("Connection error: " + err.message);
  } finally {
    btn.innerText = originalText;
    btn.disabled = false;
  }
});

function viewTranscript(sessionId) {
  const session = globalSessions.find(s => s.session_id === sessionId);
  if (!session) return;
  
  const modal = document.getElementById("transcript-modal");
  const content = document.getElementById("transcript-content");
  
  document.getElementById("modal-title").innerText =
    `Transcript: ${session.email} · ${session.status} · Score: ${session.final_score || "N/A"}`;
  content.innerHTML = "";
  
  if (!session.transcript || session.transcript.length === 0) {
    content.innerHTML = "<p>No transcript data available.</p>";
  } else {
    session.transcript.forEach((turn, idx) => {
      const question = document.createElement("div");
      question.className = "chat-bubble chat-ai";
      question.textContent = `Q${idx + 1}${turn.competency ? " · " + turn.competency : ""}: ${turn.question}`;
      const answer = document.createElement("div");
      answer.className = "chat-bubble chat-user";
      answer.textContent = turn.answer == null ? "Unanswered" : `Answer: ${turn.answer}`;
      const result = document.createElement("p");
      if (turn.evaluation?.technical_correctness_rating != null) {
        const weight = turn.parent_turn_id ? " · Follow-up, excluded from final score" : "";
        result.textContent = `Score: ${turn.evaluation.technical_correctness_rating}/10${weight}`;
        if (turn.evaluation.feedback) result.textContent += ` · ${turn.evaluation.feedback}`;
      } else {
        result.textContent = turn.status === "unscored" ? "Evaluation unavailable" : "No evaluation";
      }
      content.append(question, answer, result);
      const mode = turn.scoring_method || turn.evaluation?.evaluation_method;
      const evaluatorVersion = turn.scoring_version || turn.evaluation?.evaluator_version;
      if (mode || evaluatorVersion) {
        const evaluator = document.createElement("p");
        evaluator.textContent = [mode, evaluatorVersion].filter(Boolean).join(" · ");
        content.append(evaluator);
      }
      if (turn.rubric_status === "review_required") {
        const rubricStatus = document.createElement("p");
        rubricStatus.textContent = "Rubric review required. This turn uses the original evaluation method.";
        content.append(rubricStatus);
      }
      if (Array.isArray(turn.evaluation?.criterion_assessments)) {
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = `Scoring evidence · ${turn.evaluation.answer_outcome}`;
        details.append(summary);
        for (const criterion of turn.evaluation.criterion_assessments) {
          const item = document.createElement("p");
          const quotes = criterion.evidence.map(e =>
            `${e.source === "previous_answer" ? "Previous answer" : "Answer"}: “${e.quote}”`);
          item.textContent = [
            `${criterion.concept} · ${criterion.score}/4 · ${criterion.weight}% · ${criterion.status}`,
            criterion.explanation,
            ...quotes,
            ...criterion.missing_or_incorrect
          ].join(" · ");
          details.append(item);
        }
        content.append(details);
      }
    });
  }
  
  modal.classList.remove("hidden");
}

function closeModal() {
  document.getElementById("transcript-modal").classList.add("hidden");
}

function downloadCSV() {
  const tbody = document.getElementById("links-body");
  const rows = tbody.querySelectorAll("tr");
  if (rows.length === 0) {
    alert("No links to download.");
    return;
  }
  
  const csvCell = (value) => {
    const safe = /^[\s]*[=+@-]|^[\t\r\n]/.test(value) ? "'" + value : value;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const lines = ["Email,Interview_Link"];
  rows.forEach(row => {
    const email = row.cells[0].innerText;
    const link = row.cells[1].querySelector("input").value;
    lines.push([email, link].map(csvCell).join(","));
  });
  
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.setAttribute("href", url);
  link.setAttribute("download", "interview_links.csv");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
