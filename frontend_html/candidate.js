const API_BASE_URL = window.location.origin;
const urlParams = new URLSearchParams(window.location.search);
const token = urlParams.get('token');
let isInterviewRunning = false;
let resumeAvailable = false;
let activeTurnId = null;
let isSubmitting = false;
let isStartingRecording = false;
let checkingDeadline = false;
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
    let session;
    if (res.ok && (recovery.status === 'ready' || recovery.status === 'success')) {
      const invitation = await fetch(API_BASE_URL + `/session/${encodeURIComponent(token)}`, {
        cache: 'no-store'
      }).catch(() => null);
      if (invitation?.ok) {
        session = await invitation.json().catch(() => null);
        if (session?.voice) {
          const candidate = new URL('/app/candidate', window.location.origin);
          candidate.searchParams.set('token', token);
          window.location.replace(candidate);
          return;
        }
      }
    }
    if (res.ok && recovery.status === 'success') {
      const form = document.getElementById('start-form');
      form.noValidate = true;
      for (const input of form.querySelectorAll('input')) input.disabled = true;
      form.querySelector('button').innerText = "Resume Interview";
      document.getElementById('setup-subtitle').innerText = "Your interview is in progress.";
      resumeAvailable = true;
    } else if (res.ok && recovery.status === 'ready') {
      if (!session) throw new Error("Could not load the invitation.");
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
    formData.append('session_id', token);
    
    const parseRes = await fetch(API_BASE_URL + '/interview/parse-resume', {
      method: 'POST',
      body: formData
    });
    const parseData = await parseRes.json();
    if (!parseRes.ok) throw new Error(typeof parseData.detail === "string" ? parseData.detail : "Could not read the uploaded PDF.");
    const resumeText = parseData.text;
    
    btn.innerText = "Initializing Interview...";
    
    // 2. Start Interview
    const res = await fetch(API_BASE_URL + '/interview/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: token, name, email, resume_text: resumeText,
        proctor_consent: document.getElementById("camera-consent").checked })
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
  if (data.proctor_consent) startProctoring();

  updateInterviewClock(data);
  if (isInterviewRunning) playTTS(data.question, data.audio_url);
}

function updateInterviewClock(data) {
  const timer = document.getElementById('interview-timer');
  timer.style.display = 'block';
  clearInterval(interviewTimerInterval);
  const remaining = data.remaining_seconds ?? Math.max(0, (Date.parse(data.expires_at) - Date.now()) / 1000);
  const deadline = performance.now() + remaining * 1000;
  const tick = () => {
    const seconds = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    timer.textContent = `${Math.floor(seconds / 60).toString().padStart(2, '0')}:${(seconds % 60).toString().padStart(2, '0')}`;
    if (seconds === 0) {
      clearInterval(interviewTimerInterval);
      handleTimeUp();
    }
  };
  interviewTimerInterval = setInterval(tick, 1000);
  tick();
}

async function handleTimeUp() {
  if (!isInterviewRunning || checkingDeadline) return;
  checkingDeadline = true;
  const endpoint = API_BASE_URL + '/interview/event';
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: token, event: 'timeout' }),
      });
      const data = await response.json();
      if (response.status === 409 && data.detail?.code === 'deadline_not_reached') {
        checkingDeadline = false;
        if (isInterviewRunning) updateInterviewClock(data.detail);
        return;
      }
      if (response.ok && data.status === 'terminated') {
        checkingDeadline = false;
        handleBackendResponse(data);
        return;
      }
    } catch {
      // A transient failure does not establish that the server finalized.
    }
    if (attempt < 2) await new Promise(resolve => setTimeout(resolve, 2000));
  }
  if (isInterviewRunning) {
    const status = document.getElementById('mic-status');
    status.textContent = 'Could not confirm the interview status. Reload to reconnect.';
  }
}

async function refreshInterviewClock() {
  if (!isInterviewRunning || checkingDeadline || isSubmitting || document.hidden) return;
  const resumedTurn = activeTurnId;
  try {
    const response = await fetch(API_BASE_URL + `/session/${encodeURIComponent(token)}/resume`, { cache: 'no-store' });
    if (!response.ok || !isInterviewRunning || resumedTurn !== activeTurnId) return;
    const state = await response.json();
    if (state.status === 'terminated') handleBackendResponse(state);
    else if (state.status === 'success' && state.turn_id === activeTurnId) updateInterviewClock(state);
    else if (state.status === 'success') {
      document.getElementById('mic-status').textContent = 'The interview advanced in another tab. Reload to reconnect.';
    }
  } catch {
    // The server still holds the authoritative deadline and interview state.
  }
}
document.addEventListener('visibilitychange', refreshInterviewClock);
window.addEventListener('online', refreshInterviewClock);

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
function stopLocalCamera() {
  clearInterval(proctorInterval);
  videoStream?.getTracks().forEach(track => track.stop());
  videoStream = null;
  document.getElementById('proctor-video').srcObject = null;
  document.getElementById('proctor-status').textContent = 'Camera off';
  document.getElementById('stop-camera').classList.add('hidden');
}

async function startProctoring() {
  const video = document.getElementById('proctor-video');
  const status = document.getElementById('proctor-status');
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true });
    if (!isInterviewRunning) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    videoStream = stream;
    video.srcObject = stream;
    status.textContent = 'Camera active';
    document.getElementById('stop-camera').classList.remove('hidden');
    stream.getVideoTracks().forEach(track => track.addEventListener('ended', stopLocalCamera, { once: true }));
    const canvas = document.createElement('canvas');
    let sending = false;
    proctorInterval = setInterval(async () => {
      if (!videoStream || !isInterviewRunning || sending || !video.videoWidth) return;
      const scale = Math.min(1, 480 / Math.max(video.videoWidth, video.videoHeight));
      canvas.width = Math.round(video.videoWidth * scale);
      canvas.height = Math.round(video.videoHeight * scale);
      canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
      sending = true;
      try {
        const response = await fetch(API_BASE_URL + '/interview/proctor/frame', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: token, image_data: canvas.toDataURL('image/jpeg', 0.5) }),
        });
        if (response.ok) {
          const data = await response.json();
          if (data.status === 'terminated') handleBackendResponse(data);
        }
      } catch {
        // Monitoring never blocks answering.
      } finally {
        sending = false;
      }
    }, 5000);
  } catch {
    status.textContent = 'Camera unavailable. You can continue.';
  }
}

document.getElementById('stop-camera').addEventListener('click', async () => {
  stopLocalCamera();
  try {
    const response = await fetch(API_BASE_URL + '/interview/monitoring/stop', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: token }),
    });
    if (!response.ok) throw new Error();
  } catch {
    document.getElementById('proctor-status').textContent = 'Camera off. Withdrawal could not be saved; refuse camera permission if reconnecting.';
  }
});

// MICROPHONE
document.getElementById('mic-btn').addEventListener('click', () => {
  if (retryAudio) submitRecording(retryAudio);
  else if (!isRecording) startRecording();
  else stopRecording();
});

async function startRecording() {
  if (!isInterviewRunning || checkingDeadline || !activeTurnId || isSubmitting || isRecording || isStartingRecording || retryAudio) return;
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
  if (!isInterviewRunning || checkingDeadline || isSubmitting || recording.turnId !== activeTurnId) return;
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
  if (!txt || !isInterviewRunning || checkingDeadline || isSubmitting || !activeTurnId) return;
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
    stopLocalCamera();
    return;
  }
  
  if (data.question) {
    activeTurnId = data.turn_id;
    addChat('ai', data.question);
    document.getElementById('current-question-text').innerText = data.question;
    playTTS(data.question, data.audio_url);
  }
}

async function playTTS(_text, url) {
  const audio = document.getElementById('tts-audio');
  audio.hidden = !url;
  if (!url) return;
  audio.src = url.startsWith('http') ? url : API_BASE_URL + url;
  try {
    await audio.play();
  } catch {
    // Keep the play controls and written question available.
  }
}
