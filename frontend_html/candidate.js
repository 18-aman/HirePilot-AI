const API_BASE_URL = "https://hirepilot-backend-jlaw.onrender.com";
const urlParams = new URLSearchParams(window.location.search);
const token = urlParams.get('token');
let isInterviewRunning = false;
let resumeAvailable = false;
let activeTurnId = null;
let isSubmitting = false;
let isStartingRecording = false;
let retryAudio = null;
let discardRecordedAudio = false;

// Proctoring
let videoStream = null;
let proctorInterval = null;

// Mic
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let audioContext = null;
let analyser = null;
let silenceStartTime = 0;
let recordingStartTime = 0;
let maxTimeout = null;
let silenceInterval = null;
let timerInterval = null;
let interviewTimerInterval = null;

const SILENCE_THRESHOLD = 50; // Increased to 50 to strictly filter out background/fan noise
const MAX_DURATION = 120000;
let hasSpoken = false;

document.addEventListener('DOMContentLoaded', async () => {
  if (!token) {
    alert("No interview token found in URL.");
    return;
  }
  
  try {
    const res = await fetch(API_BASE_URL + `/session/${encodeURIComponent(token)}/resume`, { cache: 'no-store' });
    const recovery = await res.json();
    
    if (res.status === 410 || res.status === 404 || res.status === 403) {
      showClosedInterview(recovery.detail || "This interview link has expired or is invalid.");
      return;
    }

    if (res.ok && recovery.status === 'terminated') {
      showClosedInterview("This interview has ended.");
      return;
    }
    if (res.ok && recovery.status === 'success') {
      const form = document.getElementById('start-form');
      form.noValidate = true;
      for (const input of form.querySelectorAll('input')) input.disabled = true;
      form.querySelector('button').innerText = "Resume Interview";
      document.getElementById('setup-subtitle').innerText = "Your interview is in progress.";
      resumeAvailable = true;
    } else if (res.ok && recovery.status === 'ready') {
      const invitation = await fetch(API_BASE_URL + `/session/${encodeURIComponent(token)}`, { cache: 'no-store' });
      if (!invitation.ok) throw new Error("Could not load the invitation.");
      const session = await invitation.json();
      const emailInput = document.getElementById('email');
      emailInput.value = session.email;
      if (session.role_name) {
        document.getElementById('setup-subtitle').innerText = `Interviewing for: ${session.role_name}`;
      }
    }
  } catch (err) {
    console.error("Could not fetch session info", err);
  }
  
  // Create visualizer bars
  const vis = document.getElementById('visualizer');
  for(let i=0; i<30; i++){
    const b = document.createElement('div');
    b.className = 'bar';
    vis.appendChild(b);
  }
  
  // Continuous Mic loop
  const ttsAudio = document.getElementById('tts-audio');
  ttsAudio.addEventListener('ended', () => {
    if (isInterviewRunning && !isRecording) {
      startRecording();
    }
  });
  
  // Anti-Cheating: Prevent right-click and paste
  document.addEventListener('contextmenu', e => e.preventDefault());
  document.addEventListener('paste', e => e.preventDefault());
});
document.getElementById('start-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = e.target.querySelector('button');
  if (resumeAvailable) {
    await resumeInterview(btn);
    return;
  }
  
  const name = document.getElementById('name').value;
  const email = document.getElementById('email').value;
  const fileInput = document.getElementById('resume-file');
  
  if (!fileInput.files.length) {
    alert("Please upload your resume (PDF)");
    return;
  }
  
  btn.disabled = true;
  btn.innerText = "Parsing Resume...";
  
  try {
    // 1. Upload and Parse PDF
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    
    const parseRes = await fetch(API_BASE_URL + '/interview/parse-resume', {
      method: 'POST',
      body: formData
    });
    if (!parseRes.ok) throw new Error("Failed to parse resume");
    const parseData = await parseRes.json();
    const resumeText = parseData.text;
    
    btn.innerText = "Initializing Interview...";
    
    // 2. Start Interview
    const res = await fetch(API_BASE_URL + '/interview/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: token, name, email, resume_text: resumeText })
    });
    
    const data = await res.json();
    if (!res.ok) {
      alert("Error: " + (data.detail || 'Unknown error'));
      btn.disabled = false;
      return;
    }
    
    beginInterview(data);
    
  } catch (err) {
    alert("Connection error: " + err.message);
    btn.disabled = false;
    btn.innerText = "Start Interview";
  }
});

function showClosedInterview(message) {
  document.getElementById('setup-subtitle').textContent = message;
  document.getElementById('start-form').classList.add('hidden');
}

async function resumeInterview(button) {
  button.disabled = true;
  button.textContent = "Restoring Interview…";
  const endpoint = API_BASE_URL + `/session/${encodeURIComponent(token)}/resume`;
  try {
    let response = await fetch(endpoint, { cache: 'no-store' });
    let data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not restore the interview.");
    if (data.status === 'success' && data.pending_submission) {
      const pending = await fetch(API_BASE_URL + '/interview/resume-pending', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: token, turn_id: data.turn_id })
      });
      if (!pending.ok) throw new Error("The last answer is still being processed. Please retry.");
      response = await fetch(endpoint, { cache: 'no-store' });
      data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not restore the interview.");
    }
    if (data.status === 'terminated') {
      showClosedInterview("This interview has ended.");
    } else if (data.status === 'success') {
      beginInterview(data);
    }
  } catch (error) {
    document.getElementById('setup-subtitle').textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Resume Interview";
  }
}

function beginInterview(data) {
  document.getElementById('setup-view').classList.add('hidden');
  document.getElementById('interview-view').classList.remove('hidden');
  for (const turn of data.completed_turns || []) {
    addChat('ai', turn.question);
    addChat('user', turn.answer);
  }
  addChat('ai', data.question);
  document.getElementById('current-question-text').innerText = data.question;
  isInterviewRunning = true;
  activeTurnId = data.turn_id;
  startProctoring();

  const timer = document.getElementById('interview-timer');
  timer.style.display = 'block';
  const deadline = data.remaining_seconds == null
    ? Date.parse(data.expires_at)
    : Date.now() + 1000 * data.remaining_seconds;
  const updateTimer = () => {
    const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    const minutes = Math.floor(remaining / 60).toString().padStart(2, '0');
    const seconds = (remaining % 60).toString().padStart(2, '0');
    timer.innerText = `${minutes}:${seconds}`;
    if (remaining === 0) {
      clearInterval(interviewTimerInterval);
      handleTimeUp();
    }
  };
  interviewTimerInterval = setInterval(updateTimer, 1000);
  updateTimer();
  if (isInterviewRunning) playTTS(data.question, data.audio_url);
}

async function handleTimeUp() {
  isInterviewRunning = false;
  addChat('ai', "Time is up. Your interview is being saved.");
  document.getElementById('mic-btn').disabled = true;
  document.getElementById('text-submit').disabled = true;
  document.getElementById('text-answer').disabled = true;
  clearInterval(proctorInterval);
  if (videoStream) videoStream.getTracks().forEach(t => t.stop());
  stopRecording();
  
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const res = await fetch(API_BASE_URL + '/interview/event', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: token, event: 'timeout' })
      });
      if (res.ok) {
        document.getElementById('mic-status').innerText = "Interview saved.";
        return;
      }
    } catch (err) {
      console.error("Could not save interview timeout", err);
    }
    if (attempt < 2) await new Promise(resolve => setTimeout(resolve, 1000));
  }
  document.getElementById('mic-status').innerText = "Could not confirm that the interview was saved.";
}

function addChat(role, text) {
  if (!text) return;
  const box = document.getElementById('chat-box');
  const bubble = document.createElement('div');
  bubble.className = `chat-bubble chat-${role}`;
  const label = document.createElement('strong');
  label.textContent = role === 'ai' ? 'AI:' : 'You:';
  bubble.append(label, ' ' + text);
  box.appendChild(bubble);
  box.scrollTop = box.scrollHeight;
}

// PROCTORING
async function startProctoring() {
  try {
    const videoElem = document.getElementById('proctor-video');
    videoStream = await navigator.mediaDevices.getUserMedia({ video: true });
    videoElem.srcObject = videoStream;
    document.getElementById('proctor-status').innerText = "🟢 Proctoring Active";
    
    // Strict Fullscreen Enforcement
    try {
      if (document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
    } catch (err) {
      console.log("Fullscreen request denied", err);
    }
    
    // Send frames to backend every 5 seconds
    proctorInterval = setInterval(() => {
      if (!videoStream || !isInterviewRunning) return;
      
      const canvas = document.createElement('canvas');
      canvas.width = videoElem.videoWidth;
      canvas.height = videoElem.videoHeight;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(videoElem, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.5);
      
      fetch(API_BASE_URL + '/interview/proctor/frame', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: token, image_data: dataUrl })
      }).then(r => r.json()).then(d => {
        if (d.reason === "proctoring") {
          terminateDueToProctoring();
        }
      }).catch(e => console.error("Proctor API Error", e));
      
    }, 5000);
    
    // Tab Visibility Tracking
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && isInterviewRunning) {
        sendProctorData(100, ["TAB_SWITCH"]);
      }
    });
    
    // Fullscreen Exit Tracking
    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && isInterviewRunning) {
        sendProctorData(100, ["LEFT_FULLSCREEN"]);
      }
    });
    
  } catch (e) {
    console.error(e);
    document.getElementById('proctor-status').innerText = "🔴 Camera access denied";
    sendProctorData(60, ["NO_CAMERA"]);
  }
}

function terminateDueToProctoring() {
  if (!isInterviewRunning) return;
  isInterviewRunning = false;
  addChat('ai', "Multiple severe proctoring violations were detected. Your session has been closed.");
  document.getElementById('mic-btn').disabled = true;
  document.getElementById('text-submit').disabled = true;
  document.getElementById('text-answer').disabled = true;
  clearInterval(proctorInterval);
  clearInterval(interviewTimerInterval);
  if (videoStream) videoStream.getTracks().forEach(t => t.stop());
  stopRecording();
}

async function sendProctorData(penalty, flags) {
  try {
    const res = await fetch(API_BASE_URL + '/interview/proctor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: token, trust_penalty: penalty, flags: flags })
    });
    const d = await res.json();
    if (d.reason === "proctoring") {
      terminateDueToProctoring();
    }
  } catch(e) {
    console.error(e);
  }
}

// MICROPHONE
document.getElementById('mic-btn').addEventListener('click', () => {
  if (retryAudio) submitRecording(retryAudio);
  else if (!isRecording) startRecording();
  else stopRecording();
});

async function startRecording() {
  if (!isInterviewRunning || !activeTurnId || isSubmitting || isRecording || isStartingRecording || retryAudio) return;
  const turnId = activeTurnId;
  isStartingRecording = true;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (!isInterviewRunning || isSubmitting || turnId !== activeTurnId) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    audioChunks = [];
    discardRecordedAudio = false;
    hasSpoken = false;
    recordingStartTime = Date.now();
    silenceStartTime = Date.now();
    mediaRecorder = new MediaRecorder(stream);
    
    mediaRecorder.ondataavailable = e => {
      if (e.data.size > 0) audioChunks.push(e.data);
    };
    
    mediaRecorder.onstop = () => onStop(turnId);
    
    // Audio Context for Silence
    audioContext = new (window.AudioContext || window.webkitAudioContext)();
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 256;
    const source = audioContext.createMediaStreamSource(stream);
    source.connect(analyser);
    
    mediaRecorder.start();
    isRecording = true;
    document.getElementById('mic-btn').classList.add('recording');
    document.getElementById('mic-status').innerText = "Listening...";
    document.getElementById('mic-timer').classList.remove('hidden');
    
    let startTime = Date.now();
    timerInterval = setInterval(() => {
      const elapsed = Date.now() - startTime;
      const secs = Math.floor(elapsed / 1000);
      document.getElementById('mic-timer').innerText = `00:${secs.toString().padStart(2, '0')} / 02:00`;
    }, 1000);
    
    maxTimeout = setTimeout(() => { stopRecording(); }, MAX_DURATION);
    silenceInterval = setInterval(monitorSilence, 100);
    
  } catch (e) {
    alert("Microphone access denied.");
  } finally {
    isStartingRecording = false;
  }
}

function monitorSilence() {
  if (!analyser) return;
  const data = new Uint8Array(analyser.frequencyBinCount);
  analyser.getByteFrequencyData(data);
  let sum = 0;
  for(let i=0; i<data.length; i++) sum += data[i];
  let avg = sum / data.length;
  
  // Update visualizer
  const bars = document.querySelectorAll('.bar');
  bars.forEach((b, i) => {
    const val = data[i % data.length];
    b.style.height = Math.max(5, (val / 255) * 40) + 'px';
  });
  
  if (avg < SILENCE_THRESHOLD) {
    if (silenceStartTime === 0) {
      silenceStartTime = Date.now();
    } else {
      const now = Date.now();
      const silentDuration = now - silenceStartTime;
      
      if (!hasSpoken) {
        // Hasn't spoken yet. Give them exactly 45 seconds from the start.
        if (now - recordingStartTime >= 45000) {
          stopRecording();
        }
      } else {
        // Has spoken. If they stop for 10 continuous seconds, process it.
        if (silentDuration >= 10000) {
          stopRecording();
        }
      }
    }
  } else {
    // Volume exceeds threshold, so they are speaking
    hasSpoken = true;
    silenceStartTime = 0; // Reset continuous silence timer
  }
}

function stopRecording(discard = false) {
  if (discard) discardRecordedAudio = true;
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
}

async function onStop(turnId) {
  isRecording = false;
  document.getElementById('mic-btn').classList.remove('recording');
  document.getElementById('mic-timer').classList.add('hidden');
  clearTimeout(maxTimeout);
  clearInterval(silenceInterval);
  clearInterval(timerInterval);
  if (audioContext && audioContext.state !== 'closed') audioContext.close();
  mediaRecorder.stream.getTracks().forEach(track => track.stop());

  if (discardRecordedAudio || !isInterviewRunning || isSubmitting || turnId !== activeTurnId) return;
  const mime = mediaRecorder.mimeType || audioChunks[0]?.type || 'audio/webm';
  const extension = mime.includes('mp4') ? 'mp4' : mime.includes('ogg') ? 'ogg' :
    mime.includes('wav') ? 'wav' : 'webm';
  const blob = new Blob(audioChunks, { type: mime });
  if (blob.size) await submitRecording({ turnId, blob, extension });
}

async function submitRecording(recording) {
  if (!isInterviewRunning || isSubmitting || recording.turnId !== activeTurnId) return;
  isSubmitting = true;
  document.getElementById('mic-status').innerText = "Processing audio…";
  const formData = new FormData();
  formData.append('session_id', token);
  formData.append('turn_id', recording.turnId);
  formData.append('audio', recording.blob, 'answer.' + recording.extension);
  try {
    const res = await fetch(API_BASE_URL + '/interview/answer/audio', { method: 'POST', body: formData });
    const data = await res.json();
    if (!res.ok) {
      retryAudio = res.status >= 500 ? recording : null;
      document.getElementById('mic-status').innerText = retryAudio ?
        "Audio was not accepted. Press the mic to retry." : (data.detail || "Could not accept audio.");
      return;
    }
    retryAudio = null;
    handleBackendResponse(data);
  } catch (err) {
    retryAudio = recording;
    document.getElementById('mic-status').innerText = "Audio was not accepted. Press the mic to retry.";
  } finally {
    isSubmitting = false;
  }
}

document.getElementById('text-submit').addEventListener('click', async () => {
  const input = document.getElementById('text-answer');
  const txt = input.value.trim();
  if (!txt || !isInterviewRunning || isSubmitting || !activeTurnId) return;
  isSubmitting = true;
  stopRecording(true);
  document.getElementById('mic-status').innerText = "Sending text…";
  try {
    const res = await fetch(API_BASE_URL + '/interview/answer', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: token, turn_id: activeTurnId, answer_text: txt })
    });
    const data = await res.json();
    if (!res.ok) {
      document.getElementById('mic-status').innerText = data.detail || "Could not accept text. Retry this answer.";
      return;
    }
    retryAudio = null;
    if (input.value.trim() === txt) input.value = '';
    if (isInterviewRunning && data.answered_turn_id) addChat('user', txt);
    handleBackendResponse(data);
  } catch (err) {
    document.getElementById('mic-status').innerText = "Could not accept text. Retry this answer.";
  } finally {
    isSubmitting = false;
  }
});

function handleBackendResponse(data) {
  document.getElementById('mic-status').innerText = "Ready";
  
  if (!isInterviewRunning) return; // Prevent race conditions if terminated locally
  
  if (data.transcript) {
    addChat('user', data.transcript);
  }
  
  if (data.status === 'terminated') {
    addChat('ai', "The interview has concluded. Thank you!");
    isInterviewRunning = false;
    document.getElementById('mic-btn').disabled = true;
    document.getElementById('text-submit').disabled = true;
    clearInterval(proctorInterval);
    clearInterval(interviewTimerInterval);
    stopRecording();
    if(videoStream) videoStream.getTracks().forEach(t => t.stop());
    return;
  }
  
  if (data.question) {
    activeTurnId = data.turn_id;
    addChat('ai', data.question);
    document.getElementById('current-question-text').innerText = data.question;
    playTTS(data.question, data.audio_url);
  } else {
    // If there's no question but still running (e.g. text input), start recording
    if (isInterviewRunning && !isRecording) {
      startRecording();
    }
  }
}

async function playTTS(text, url) {
  if (url) {
    const audio = document.getElementById('tts-audio');
    audio.src = url.startsWith('http') ? url : API_BASE_URL + url;
    try {
      await audio.play();
    } catch (e) {
      console.warn("Autoplay blocked or audio failed:", e);
      // Fallback: if audio fails to play, skip to recording so the interview doesn't freeze
      if (isInterviewRunning && !isRecording) {
        startRecording();
      }
    }
  } else {
    // Fallback or explicit call if edge-tts failed
    console.log("No audio URL provided, skipping playback.");
    if (isInterviewRunning && !isRecording) {
      setTimeout(() => startRecording(), 1000);
    }
  }
}

