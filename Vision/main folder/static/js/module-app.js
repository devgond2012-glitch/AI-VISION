(function () {
  const moduleNames = {
    home: "Home",
    chat: "Chat",
    memory: "Memory",
    search: "Search",
    media: "Media Studio",
    documents: "PDF & Docs",
    voice: "Voice",
    live: "Live Activity",
    settings: "Settings",
    "house-price": "House Price"
  };
  let earthCleanup = [];
  let documentText = "";
  let editingMemoryId = "";
  let activeSession = "";
  let provider = "groq";
  let searchEnabled = true;
  let moduleRenderId = 0;
  let liveScreenStream = null;
  let desktopScreenCaptureEnabled = false;
  let liveScreenCleanup = null;
  const moduleContent = () => document.getElementById("module-content");

  function escapeHtml(value) {
    return String(value || "").replace(/[&<>"']/g, character => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[character]);
  }

  function heading(title, description, eyebrow) {
    return `<header class="module-heading"><div><span class="module-eyebrow">${escapeHtml(eyebrow || "AI VISION / MODULE")}</span><h1>${escapeHtml(title)}</h1><p>${escapeHtml(description)}</p></div></header>`;
  }

  function setStatus(message, kind) {
    const status = moduleContent().querySelector(".module-status");
    if (!status) return;
    status.textContent = message || "";
    status.dataset.kind = kind || "";
  }

  function loadingButton(form, active) {
    const button = form.querySelector('[type="submit"]');
    if (!button) return;
    if (!button.dataset.label) button.dataset.label = button.textContent;
    button.disabled = active;
    button.textContent = active ? "Working…" : button.dataset.label;
  }

  async function jsonRequest(url, options) {
    let response;
    try {
      response = await fetch(url, options);
    } catch (error) {
      if (error instanceof TypeError) {
        throw new Error(`Vision's local service is unreachable (${url}). Make sure the desktop app is running and retry.`);
      }
      throw error;
    }

    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error(`Vision's local service returned an unreadable response (${response.status}, ${url}).`);
    }
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
    return data;
  }

  function renderMemory(data) {
    const content = moduleContent();
    const list = content.querySelector(".memory-list");
    list.replaceChildren();
    const profileEntries = Object.entries(data.profile || {});
    const notes = Array.isArray(data.notes) ? data.notes : [];
    const memories = Array.isArray(data.memories) ? data.memories : [];
    const saved = content.querySelector(".memory-saved");
    saved.replaceChildren();

    if (profileEntries.length) {
      const card = document.createElement("article");
      card.className = "memory-entry";
      const title = document.createElement("strong");
      title.textContent = "Learned preferences";
      card.appendChild(title);
      profileEntries.forEach(([key, value]) => {
        const paragraph = document.createElement("p");
        paragraph.textContent = `${key}: ${value}`;
        card.appendChild(paragraph);
      });
      saved.appendChild(card);
    }

    if (notes.length) {
      const card = document.createElement("article");
      card.className = "memory-entry";
      const title = document.createElement("strong");
      title.textContent = "Learning notes";
      card.appendChild(title);
      notes.forEach(note => {
        const paragraph = document.createElement("p");
        paragraph.textContent = `${note.question || "Saved note"}: ${note.answer || ""}`;
        card.appendChild(paragraph);
      });
      saved.appendChild(card);
    }

    memories.forEach(entry => {
      const card = document.createElement("article");
      card.className = "memory-entry";
      const title = document.createElement("strong");
      title.textContent = entry.title || "Saved memory";
      const paragraph = document.createElement("p");
      paragraph.textContent = entry.content || "";
      const actions = document.createElement("div");
      actions.className = "module-row";
      actions.style.marginTop = "10px";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.dataset.memoryEdit = entry.id;
      edit.textContent = "Edit";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "module-button secondary";
      remove.dataset.memoryDelete = entry.id;
      remove.textContent = "Delete";
      actions.append(edit, remove);
      card.append(title, paragraph, actions);
      list.appendChild(card);
    });

    const empty = content.querySelector(".memory-empty");
    if (empty) empty.hidden = Boolean(profileEntries.length || notes.length || memories.length);
    const exportButton = content.querySelector("[data-memory-export]");
    if (exportButton) exportButton.disabled = !(
      profileEntries.length || notes.length || memories.length
    );
    content._visionMemory = data;
  }

  async function loadMemory() {
    const content = moduleContent();
    const saved = content.querySelector(".memory-saved");
    if (!saved) return;
    saved.textContent = "Loading saved memory…";
    try {
      const data = await jsonRequest(`/api/memory?session_id=${encodeURIComponent(activeSession)}`);
      renderMemory(data);
    } catch (error) {
      saved.textContent = error.message;
      setStatus(error.message, "error");
    }
  }

  function renderSearchResults(sources) {
    const container = moduleContent().querySelector(".search-results");
    container.replaceChildren();
    if (!sources.length) {
      container.innerHTML = '<div class="module-empty-state"><strong>No results</strong><span>Try a different query.</span></div>';
      return;
    }
    sources.forEach(source => {
      const card = document.createElement("article");
      card.className = "search-result";
      const title = document.createElement("strong");
      title.textContent = source.title || "Search result";
      const snippet = document.createElement("p");
      snippet.textContent = source.content || "";
      const link = document.createElement("a");
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = source.url || "Open source";
      card.append(title, snippet, link);
      container.appendChild(card);
    });
  }

  function renderSearchHistory() {
    const list = moduleContent().querySelector(".search-history");
    if (!list) return;
    let history = [];
    try {
      const stored = JSON.parse(localStorage.getItem("vision_search_history") || "[]");
      history = Array.isArray(stored) ? stored.slice(0, 8) : [];
    } catch (error) {
      console.warn("Search history could not be read:", error);
    }
    list.replaceChildren();
    if (!history.length) {
      const empty = document.createElement("p");
      empty.className = "module-empty";
      empty.textContent = "Searches you run will appear here on this device.";
      list.appendChild(empty);
      return;
    }
    history.forEach(query => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "module-button secondary";
      button.dataset.searchAgain = query;
      button.textContent = query;
      list.appendChild(button);
    });
  }

  function saveSearch(query) {
    let history = [];
    try {
      const stored = JSON.parse(localStorage.getItem("vision_search_history") || "[]");
      history = Array.isArray(stored) ? stored : [];
    } catch (error) {
      console.warn("Search history could not be read:", error);
    }
    localStorage.setItem(
      "vision_search_history",
      JSON.stringify([query, ...history.filter(item => item !== query)].slice(0, 20))
    );
    renderSearchHistory();
  }

  function appendModuleReply(reply, imageUrl) {
    const result = moduleContent().querySelector(".media-result");
    if (!result) return null;
    result.replaceChildren();
    if (imageUrl) {
      const image = document.createElement("img");
      image.src = imageUrl;
      image.alt = "AI generated image";
      image.style.cssText = "width:min(100%,720px);border-radius:14px;border:1px solid rgba(32,164,255,.25)";
      result.appendChild(image);
    }
    if (reply) {
      const paragraph = document.createElement("p");
      paragraph.className = "module-status";
      paragraph.textContent = reply;
      result.appendChild(paragraph);
    }
    return result;
  }

  async function pollVideo(statusUrl, result) {
    const deadline = Date.now() + 10 * 60 * 1000;
    while (Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      const data = await jsonRequest(statusUrl);
      if (data.status === "completed" && data.video_url) {
        result.replaceChildren();
        const video = document.createElement("video");
        video.controls = true;
        video.src = data.video_url;
        video.style.cssText = "width:min(100%,760px);border-radius:14px";
        result.appendChild(video);
        return;
      }
      if (data.status === "failed" || data.status === "not_found") {
        throw new Error(data.error || "Video generation failed.");
      }
    }
    throw new Error("Video is taking too long. Check the Media page later.");
  }

  async function submitMedia(form) {
    const prompt = form.elements.prompt.value.trim();
    if (!prompt) {
      setStatus("Describe what you want to create.", "error");
      return;
    }
    loadingButton(form, true);
    setStatus("Sending your request to Vision…");
    try {
      const prefix = form.elements.kind.value === "video"
        ? "Generate video about "
        : "Generate image: ";
      const data = await jsonRequest("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: prefix + prompt,
          session_id: activeSession,
          auto_search: searchEnabled,
          memory_enabled: false,
          model: provider
        })
      });
      const result = appendModuleReply(data.reply, data.image);
      if (data.job_id && data.status_url && result) {
        setStatus(data.reply || "Video generation queued.");
        await pollVideo(data.status_url, result);
      }
      if (data.reply && !data.image && !data.job_id) setStatus(data.reply, "success");
      else if (data.image || data.job_id) setStatus("Your request has been processed.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      loadingButton(form, false);
    }
  }

  async function extractDocument(form, summarize) {
    const file = form.elements.file.files[0];
    if (!file) {
      setStatus("Choose a PDF, DOCX, TXT, or Markdown file first.", "error");
      return;
    }
    loadingButton(form, true);
    setStatus(summarize ? "Reading and summarizing your document…" : "Reading your document…");
    const body = new FormData();
    body.append("file", file);
    try {
      const data = await jsonRequest(
        summarize ? "/api/documents/summarize" : "/api/documents/extract",
        { method: "POST", body }
      );
      if (data.text !== undefined) {
        documentText = data.text;
        const preview = moduleContent().querySelector(".document-preview");
        preview.textContent = documentText;
        moduleContent().querySelector(".document-name").textContent =
          `${data.filename} · ${documentText.length.toLocaleString()} characters`;
        setStatus("Document text extracted locally. Ask a question or create a summary.", "success");
      } else {
        documentText = "";
        moduleContent().querySelector(".document-name").textContent =
          data.source_filename || file.name;
        moduleContent().querySelector(".document-preview").textContent = data.summary || data.reply || "";
        setStatus(data.reply || "Summary ready.", "success");
        if (data.pdf_url) {
          const link = moduleContent().querySelector(".document-download");
          link.href = data.pdf_url;
          link.download = data.filename || "Vision-summary.pdf";
          link.hidden = false;
          const saveButton = moduleContent().querySelector("[data-save-pdf]");
          saveButton.dataset.filename = data.filename || "Vision-summary.pdf";
          saveButton.dataset.url = data.pdf_url;
          saveButton.hidden = false;
        }
      }
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      loadingButton(form, false);
    }
  }

  async function loadVoiceSettings() {
    const select = moduleContent().querySelector("[data-voice-select]");
    const rate = moduleContent().querySelector("[data-voice-rate]");
    const rateOutput = moduleContent().querySelector("[data-voice-rate-output]");
    const savedRate = Number(localStorage.getItem("vision_voice_rate") || "0");
    rate.value = Number.isInteger(savedRate) && savedRate >= -15 && savedRate <= 15
      ? String(savedRate)
      : "0";
    localStorage.setItem("vision_voice_rate", rate.value);
    rateOutput.value = `${rate.value > 0 ? "+" : ""}${rate.value}%`;
    try {
      const response = await fetch("/voice/options");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Windows voice options are unavailable.");
      select.replaceChildren();
      data.voices.forEach(voice => {
        const option = document.createElement("option");
        option.value = voice.id;
        option.textContent = `${voice.name} (${voice.language})`;
        select.appendChild(option);
      });
      if (!data.voices.length) throw new Error("No Windows speech voices are installed.");
      select.insertBefore(new Option("Auto (match conversation language)", ""), select.firstChild);
      const savedVoice = localStorage.getItem("vision_voice_id");
      const manualVoice = localStorage.getItem("vision_voice_manual") === "true";
      select.value = manualVoice && data.voices.some(voice => voice.id === savedVoice)
        ? savedVoice
        : "";
    } catch (error) {
      select.disabled = true;
      select.replaceChildren(new Option("Windows voices are desktop-only", ""));
      setStatus(
        `${error.message} Browser speech will be used when available.`,
        "error"
      );
    }
  }

  async function saveGeneratedPdf(filename, url) {
    if (window.pywebview?.api?.save_generated_pdf) {
      const result = await window.pywebview.api.save_generated_pdf(filename);
      if (result.saved) setStatus(`Saved PDF as ${result.filename}.`, "success");
      return;
    }
    const link = document.createElement("a");
    link.href = url;
    link.download = filename || "Vision-summary.pdf";
    link.click();
  }

  async function askDocument(form) {
    const question = form.elements.question.value.trim();
    if (!documentText || !question) {
      setStatus(documentText ? "Enter a question about this document." : "Choose and extract a document first.", "error");
      return;
    }
    loadingButton(form, true);
    setStatus("Vision is answering from the uploaded document…");
    try {
      const data = await jsonRequest("/api/documents/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document: documentText,
          question,
          session_id: activeSession,
          model: provider
        })
      });
      const answer = moduleContent().querySelector(".document-answer");
      answer.textContent = data.reply;
      setStatus("Answer ready. It was limited to the document text.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      loadingButton(form, false);
    }
  }

  async function submitHousePrice(form) {
    loadingButton(form, true);
    setStatus("Calculating with the configured house-price model…");
    try {
      const data = await jsonRequest("/predict_price", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          size: form.elements.size.value,
          bedrooms: form.elements.bedrooms.value,
          bathrooms: form.elements.bathrooms.value
        })
      });
      moduleContent().querySelector(".house-price-result").textContent =
        typeof data.predicted_price === "number"
          ? `Predicted price: ${data.predicted_price} lakh`
          : data.predicted_price;
      setStatus("Prediction returned by the existing local model.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      loadingButton(form, false);
    }
  }

  async function checkMicrophonePermission() {
    const status = moduleContent().querySelector("[data-permission-status]");
    if (!status) return;
    status.textContent = "Waiting for microphone permission…";
    status.dataset.kind = "";
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("Microphone access is not available in this browser window.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach(track => track.stop());
      status.textContent = "Microphone permission granted. The permission check stopped the audio stream.";
      status.dataset.kind = "success";
    } catch (error) {
      status.textContent = error.name === "NotAllowedError"
        ? "Microphone permission was denied. Allow it in the desktop app or browser settings."
        : error.message || "Microphone permission could not be checked.";
      status.dataset.kind = "error";
    }
  }

  async function clearSavedMemory() {
    if (!window.confirm("Clear learned details, learning notes, and manually saved memories for this chat session?")) return;
    try {
      await jsonRequest(`/api/memory?session_id=${encodeURIComponent(activeSession)}`, {
        method: "DELETE"
      });
      const status = moduleContent().querySelector("[data-permission-status]");
      if (status) {
        status.textContent = "Saved memory cleared for this chat session.";
        status.dataset.kind = "success";
      }
    } catch (error) {
      const status = moduleContent().querySelector("[data-permission-status]");
      if (status) {
        status.textContent = error.message;
        status.dataset.kind = "error";
      }
    }
  }

  async function renderWorkspace() {
    setStatus("Reading the project structure locally…");
    try {
      const data = await jsonRequest("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: "/vision/struc",
          session_id: activeSession
        })
      });
      const result = moduleContent().querySelector(".live-project-result");
      if (!data.workspace) throw new Error(data.reply || "Workspace details are not available.");
      const root = document.createElement("strong");
      root.textContent = data.workspace.root_name;
      const tree = document.createElement("pre");
      tree.className = "document-preview";
      tree.textContent = data.workspace.tree;
      result.replaceChildren(root, tree);
      setStatus(data.reply, "success");
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  function stopScreenSharing(announce) {
    if (liveScreenStream) {
      liveScreenStream.getTracks().forEach(track => track.stop());
      liveScreenStream = null;
    }
    if (desktopScreenCaptureEnabled) {
      desktopScreenCaptureEnabled = false;
      window.pywebview?.api?.set_screen_capture_enabled(false).catch(error => {
        console.error("Could not disable desktop screen capture:", error);
      });
    }
    const preview = moduleContent()?.querySelector("[data-live-preview]");
    if (preview) {
      preview.pause();
      preview.srcObject = null;
      preview.hidden = true;
    }
    const shareButton = moduleContent()?.querySelector("[data-live-share]");
    const stopButton = moduleContent()?.querySelector("[data-live-stop]");
    const analyzeButton = moduleContent()?.querySelector("[data-live-analyze]");
    if (shareButton) shareButton.disabled = false;
    if (stopButton) stopButton.disabled = true;
    if (analyzeButton) analyzeButton.disabled = true;
    if (announce) setStatus("Screen sharing stopped.");
  }

  async function enableDesktopScreenCapture(enabled) {
    const api = window.pywebview?.api;
    if (typeof api?.set_screen_capture_enabled !== "function") return false;
    await api.set_screen_capture_enabled(enabled);
    desktopScreenCaptureEnabled = enabled;
    return true;
  }

  async function captureLiveScreenFrame() {
    if (liveScreenStream?.active) {
      const preview = moduleContent()?.querySelector("[data-live-preview]");
      if (!preview?.videoWidth || !preview.videoHeight) {
        throw new Error("Wait for the shared screen preview before asking about it.");
      }
      const canvas = document.createElement("canvas");
      const scale = Math.min(1, 1280 / preview.videoWidth);
      canvas.width = Math.max(1, Math.round(preview.videoWidth * scale));
      canvas.height = Math.max(1, Math.round(preview.videoHeight * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("This browser could not prepare a screen image.");
      context.drawImage(preview, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.82));
      if (!blob) throw new Error("This browser could not capture a screen image.");
      return blob;
    }

    const api = window.pywebview?.api;
    if (desktopScreenCaptureEnabled && typeof api?.capture_screen === "function") {
      const dataUrl = await api.capture_screen();
      if (typeof dataUrl !== "string" || !dataUrl.startsWith("data:image/jpeg;base64,")) {
        throw new Error("The desktop app returned an invalid screen image.");
      }
      const response = await fetch(dataUrl);
      if (!response.ok) throw new Error("The desktop screen image could not be prepared.");
      return response.blob();
    }
    return null;
  }

  async function sendScreenImage(blob, renderId, filename) {
    if (blob.size > 10 * 1024 * 1024) {
      throw new Error("Screen images must be 10 MB or smaller.");
    }
    const body = new FormData();
    body.append("message", "Analyze this screen image. Describe visible text, interface elements, and errors; do not infer hidden information.");
    body.append("session_id", activeSession);
    body.append("model", "openai");
    body.append("auto_search", "false");
    body.append("memory_enabled", "false");
    body.append("files", blob, filename || "vision-screen.jpg");
    setStatus("Sending this single image to OpenAI for analysis…");
    const response = await fetch("/chat", { method: "POST", body });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `Screen analysis failed (${response.status}).`);
    }
    if (!data.reply) throw new Error("Vision returned no screen analysis.");
    if (renderId !== moduleRenderId) return;
    const result = moduleContent().querySelector(".live-screen-result");
    result.textContent = data.reply;
    setStatus("Screen analysis complete.", "success");
  }

  async function analyzeCurrentScreen() {
    const renderId = moduleRenderId;
    try {
      const blob = await captureLiveScreenFrame();
      if (!blob) {
        setStatus("Start Live screen sharing before analyzing.", "error");
        return;
      }
      await sendScreenImage(blob, renderId);
    } catch (error) {
      if (renderId === moduleRenderId) setStatus(error.message, "error");
    }
  }

  async function startScreenSharing() {
    const renderId = moduleRenderId;
    if (liveScreenStream?.active || desktopScreenCaptureEnabled) return true;
    if (!window.isSecureContext) {
      setStatus("Screen sharing requires HTTPS or a trusted localhost connection.", "error");
      return false;
    }
    if (!navigator.mediaDevices?.getDisplayMedia) {
      try {
        if (await enableDesktopScreenCapture(true)) {
          const stopButton = moduleContent().querySelector("[data-live-stop]");
          const analyzeButton = moduleContent().querySelector("[data-live-analyze]");
          stopButton.disabled = false;
          analyzeButton.disabled = false;
          setStatus(
            "Desktop screen access is active. Still frames are captured only when you ask about the screen.",
            "success"
          );
          return true;
        }
      } catch (error) {
        setStatus(error.message || "Desktop screen capture could not start.", "error");
        return false;
      }
      setStatus("This browser cannot share its screen. Upload a screenshot instead.", "error");
      return false;
    }

    const shareButton = moduleContent().querySelector("[data-live-share]");
    const preview = moduleContent().querySelector("[data-live-preview]");
    shareButton.disabled = true;
    setStatus("Choose a screen or window in the browser permission dialog…");
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: false
      });
      if (renderId !== moduleRenderId) {
        stream.getTracks().forEach(track => track.stop());
        return false;
      }
      liveScreenStream = stream;
      preview.srcObject = stream;
      preview.hidden = false;
      await preview.play();
      if (renderId !== moduleRenderId) {
        stopScreenSharing(false);
        return false;
      }
      const stopButton = moduleContent().querySelector("[data-live-stop]");
      const analyzeButton = moduleContent().querySelector("[data-live-analyze]");
      stopButton.disabled = false;
      analyzeButton.disabled = false;
      stream.getVideoTracks()[0]?.addEventListener(
        "ended",
        () => stopScreenSharing(true),
        { once: true }
      );
      setStatus("Sharing is active. Vision captures one frame only when you ask about the screen.", "success");
      return true;
    } catch (error) {
      if (renderId !== moduleRenderId) return false;
      stopScreenSharing(false);
      setStatus(
        error.name === "NotAllowedError"
          ? "Screen sharing was canceled or permission was not granted."
          : error.message || "Could not start screen sharing.",
        "error"
      );
      return false;
    } finally {
      if (renderId === moduleRenderId && !liveScreenStream) {
        shareButton.disabled = false;
      }
    }
  }

  async function startLiveActivitySession() {
    const renderId = moduleRenderId;
    const startButton = moduleContent()?.querySelector("[data-live-start]");
    if (startButton) startButton.disabled = true;

    const screenTask = startScreenSharing();
    const voiceTask = window.VisionVoice?.startLive
      ? window.VisionVoice.startLive()
      : Promise.reject(new Error("The Live microphone is not available."));
    const [screenResult, voiceResult] = await Promise.allSettled([
      screenTask,
      voiceTask
    ]);

    if (renderId !== moduleRenderId) return false;
    if (startButton) startButton.disabled = false;
    if (voiceResult.status === "rejected" || voiceResult.value === false) {
      setStatus(
        voiceResult.status === "rejected"
          ? voiceResult.reason?.message || "The microphone could not start."
          : "The microphone could not start.",
        "error"
      );
      return false;
    }

    if (screenResult.status === "fulfilled" && screenResult.value) {
      setStatus(
        "Live is on. Ask about the screen or speak normally; one still frame is sent only for screen questions.",
        "success"
      );
    } else {
      setStatus(
        "Microphone is on. Screen sharing was not started; use Start screen sharing or upload a screenshot for visual questions.",
        "error"
      );
    }
    return true;
  }

  function stopLiveActivitySession() {
    window.VisionVoice?.stopLive?.();
    stopScreenSharing(false);
    setStatus("Live microphone and screen sharing stopped.");
  }

  async function analyzeUploadedScreenshot(form) {
    const renderId = moduleRenderId;
    const file = form.elements.screenshot.files[0];
    if (!file) {
      setStatus("Choose a screenshot first.", "error");
      return;
    }
    loadingButton(form, true);
    try {
      const extension = file.type === "image/png"
        ? "png"
        : file.type === "image/webp"
          ? "webp"
          : "jpg";
      await sendScreenImage(file, renderId, `vision-screen.${extension}`);
    } catch (error) {
      if (renderId === moduleRenderId) setStatus(error.message, "error");
    } finally {
      loadingButton(form, false);
    }
  }

  function memoryEditor(entry) {
    const form = moduleContent().querySelector("[data-memory-form]");
    form.elements.title.value = entry.title || "";
    form.elements.content.value = entry.content || "";
    editingMemoryId = entry.id;
    form.querySelector('[type="submit"]').textContent = "Save changes";
    form.scrollIntoView({ behavior: "smooth", block: "center" });
    form.elements.title.focus();
  }

  async function submitMemory(form) {
    const entry = {
      title: form.elements.title.value.trim(),
      content: form.elements.content.value.trim()
    };
    const editingId = editingMemoryId;
    try {
      const data = await jsonRequest(
        `/api/memory?session_id=${encodeURIComponent(activeSession)}`,
        {
          method: editingId ? "PATCH" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...entry, id: editingId })
        }
      );
      form.reset();
      editingMemoryId = "";
      form.querySelector('[type="submit"]').textContent = "Save memory";
      setStatus(editingId ? "Memory updated." : "Memory saved.", "success");
      await loadMemory();
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  async function deleteMemory(id) {
    if (!window.confirm("Delete this saved memory?")) return;
    try {
      await jsonRequest(`/api/memory?session_id=${encodeURIComponent(activeSession)}`, {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id })
      });
      setStatus("Memory deleted.", "success");
      await loadMemory();
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  function exportMemory() {
    const data = moduleContent()._visionMemory;
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "vision-memory.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  async function runSearch(form, queryOverride) {
    const query = String(queryOverride || form.elements.query.value).trim();
    if (!query) {
      setStatus("Enter a search query.", "error");
      return;
    }
    form.elements.query.value = query;
    loadingButton(form, true);
    window.AIStateContext?.set("searching", "Searching knowledge…");
    setStatus("Searching the web for current sources…");
    try {
      const data = await jsonRequest("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query })
      });
      renderSearchResults(data.sources || []);
      saveSearch(query);
      setStatus(`${(data.sources || []).length} sources found.`, "success");
      window.AIStateContext?.set("idle", "Search complete");
    } catch (error) {
      setStatus(error.message, "error");
      window.AIStateContext?.set("error", error.message);
    } finally {
      loadingButton(form, false);
    }
  }

  function render(route, target, settingsPanel, bridge) {
    if (liveScreenCleanup) {
      liveScreenCleanup();
      liveScreenCleanup = null;
    }
    moduleRenderId += 1;
    earthCleanup.forEach(cleanup => cleanup());
    earthCleanup = [];
    editingMemoryId = "";
    if (route !== "documents") documentText = "";
    activeSession = bridge.sessionId;
    provider = bridge.provider;
    searchEnabled = bridge.searchEnabled;
    target.replaceChildren();
    target.className = `module-page module-${route}`;

    if (route === "memory") {
      target.innerHTML = `${heading("Memory", "Review real saved preferences and learning notes. Add, edit, export, or delete memories stored for this chat session.", "PERSONAL CONTEXT")}
        <div class="module-grid">
          <section class="module-card"><h2>Save a memory</h2><form class="module-form" data-memory-form><label>Title<input name="title" maxlength="160" required placeholder="e.g. Preferred response language"></label><label>Memory<textarea name="content" maxlength="10000" required placeholder="Enter a useful fact or preference"></textarea></label><button type="submit">Save memory</button></form></section>
          <section class="module-card"><div class="module-row" style="justify-content:space-between"><h2>Saved context</h2><button class="module-button secondary" type="button" data-memory-export disabled>Export JSON</button></div><div class="memory-saved"></div><div class="memory-list"></div><div class="module-empty-state memory-empty" hidden><strong>No saved memories yet</strong><span>Vision will not invent saved context. Add a memory here or use Memory ON during chats to let it learn supported details.</span></div></section>
        </div><p class="module-status" role="status"></p>`;
      loadMemory();
    } else if (route === "search") {
      target.innerHTML = `${heading("Search", "Search the web through the configured search service and inspect the returned source links.", "WEB KNOWLEDGE")}
        <section class="module-card"><form class="module-form" data-search-form><label for="module-search-query">Search query</label><input id="module-search-query" class="module-search-input" name="query" maxlength="500" required placeholder="Search a topic, source, or current question"><div class="module-row"><button type="submit">Search the web</button><button class="module-button secondary" type="button" data-search-clear>Clear results</button></div></form><p class="module-status" role="status"></p><div class="search-results"></div></section>
        <section class="module-card" style="margin-top:14px"><h2>Recent searches · this device</h2><div class="search-history"></div></section>`;
      renderSearchHistory();
    } else if (route === "media") {
      target.innerHTML = `${heading("Media Studio", "Use the existing image and background video generation services. The page reports setup or provider errors instead of showing mock output.", "CREATE")}
        <div class="module-grid"><section class="module-card"><h2>Generate an image</h2><p>Enter a prompt for the configured image engine.</p><form class="module-form" data-media-form><input type="hidden" name="kind" value="image"><label>Image description<textarea name="prompt" required placeholder="A cinematic holographic Earth over a futuristic city"></textarea></label><button type="submit">Generate image</button></form></section>
        <section class="module-card"><h2>Generate a video</h2><p>Queue a video job and follow its real generation status.</p><form class="module-form" data-media-form><input type="hidden" name="kind" value="video"><label>Video topic<textarea name="prompt" required placeholder="Describe the video to create"></textarea></label><button type="submit">Generate video</button></form></section></div>
        <section class="module-card" style="margin-top:14px"><h2>Generation result</h2><p class="module-status" role="status"></p><div class="media-result"></div></section>`;
    } else if (route === "documents") {
      target.innerHTML = `${heading("PDF & Docs", "Upload a text-based PDF, DOCX, TXT, or Markdown document. Extraction happens locally; scanned PDFs are reported clearly because OCR is not configured.", "DOCUMENT WORKSPACE")}
        <section class="module-card"><form class="module-form" data-document-form><label>Choose document<input type="file" name="file" accept=".pdf,.docx,.txt,.md,application/pdf,text/plain,text/markdown,application/vnd.openxmlformats-officedocument.wordprocessingml.document" required></label><div class="module-row"><button type="button" data-document-extract>Extract and preview</button><button type="button" data-document-summarize>Create summary PDF</button></div></form><p class="module-status" role="status"></p><strong class="document-name"></strong><pre class="document-preview"></pre><a class="document-download module-button" hidden>Download summary PDF</a><button type="button" class="module-button secondary" data-save-pdf hidden>Save PDF as…</button></section>
        <section class="module-card" style="margin-top:14px"><h2>Ask this document</h2><form class="module-form" data-document-ask><label>Question<textarea name="question" maxlength="2000" required placeholder="Ask a question based only on the extracted document"></textarea></label><button type="submit">Ask Vision</button></form><div class="document-answer" style="margin-top:12px;color:#c5d9ee;white-space:pre-wrap"></div></section>`;
    } else if (route === "voice") {
      target.innerHTML = `${heading("Voice", "Use your browser microphone for voice input. Hosted recordings are sent to Groq for transcription; the Windows desktop app uses local Whisper. Browser speech is the hosted playback fallback.", "VOICE INTERFACE")}
        <section class="module-card" style="text-align:center"><div class="earth-interaction holographic-earth" data-listen-toggle="true">
          <canvas class="earth-canvas" aria-label="Click the holographic Earth to start or stop microphone input"></canvas>
          <img class="earth-fallback" src="/static/holographic-core.png" alt="Holographic Earth" hidden><div class="earth-platform"></div><span class="earth-state-label">Ready when you are</span></div>
          <div class="module-form" style="max-width:520px;margin:18px auto;text-align:left"><label>Desktop Windows voice<select data-voice-select aria-label="Windows speech voice"><option>Loading installed voices…</option></select></label><label>Speaking pace <span style="float:right"><output data-voice-rate-output>0%</output></span><input type="range" min="-15" max="15" step="1" value="0" data-voice-rate aria-label="Speaking pace"></label><p>Windows voice selection is desktop-only. This browser uses native speech synthesis when the server's Windows voice service is unavailable.</p></div>
          <div class="voice-controls"><button class="module-button" type="button" data-voice-listen>Start microphone</button><button class="module-button secondary" type="button" data-voice-mute aria-pressed="${bridge.voiceEnabled}">${bridge.voiceEnabled ? "Mute replies" : "Unmute replies"}</button><button class="module-button secondary" type="button" data-voice-stop>Stop audio</button></div>
          <p class="module-status" role="status">Microphone is off. Choose Start microphone or click the Earth to grant permission and begin.</p><div class="voice-transcript" role="log" aria-live="polite"></div></section>`;
      const earth = target.querySelector(".earth-interaction");
      if (window.HolographicEarth) earthCleanup.push(window.HolographicEarth.mount(earth));
      loadVoiceSettings();
    } else if (route === "live") {
      target.innerHTML = `${heading("Live Activity", "Start Live to speak continuously. Approve microphone access and choose a screen when your browser asks; one still frame is sent only when you ask a screen-related question.", "SCREEN-AWARE LIVE")}
        <section class="module-card"><span class="live-demo-badge">MIC + SCREEN · USER-CONTROLLED</span><h2 style="margin-top:14px">Talk to Vision about your screen</h2><p>On desktop, opening Live from the navigation requests microphone and screen permission. On supported browsers, choose the screen or window in the browser dialog. The Windows desktop app captures a still image only for a screen-related question; it never streams video in the background. Screen understanding uses your server's OpenAI key.</p>
        <div class="module-row"><button class="module-button" type="button" data-live-start>Start Live (mic + screen)</button><button class="module-button secondary" type="button" data-live-stop-session>Stop Live</button><button class="module-button secondary" type="button" data-live-share>Start screen sharing</button><button class="module-button secondary" type="button" data-live-stop disabled>Stop screen</button><button class="module-button secondary" type="button" data-live-analyze disabled>Analyze current screen</button></div>
        <video class="live-screen-preview" data-live-preview autoplay muted playsinline hidden aria-label="Screen sharing preview"></video>
        <form class="module-form live-screenshot-form" data-live-screenshot-form><label>Or upload a screenshot for analysis<input type="file" name="screenshot" accept="image/png,image/jpeg,image/webp" required></label><button type="submit">Analyze screenshot</button></form>
        <p class="module-status" role="status">Live is off. Choose Start Live or open Live from the navigation to request microphone and screen permission.</p><div class="live-screen-result" role="status"></div><div class="live-voice-transcript" role="log" aria-live="polite"></div>
        <div class="module-row" style="margin-top:18px"><button class="module-button secondary" type="button" data-live-project>Show my project structure</button></div><div class="live-project-result"></div></section>`;
      liveScreenCleanup = () => {
        window.VisionVoice?.stopLive?.();
        stopScreenSharing(false);
      };
      if (
        !navigator.mediaDevices?.getDisplayMedia
        && (
          typeof window.pywebview?.api?.capture_screen !== "function"
          || typeof window.pywebview?.api?.set_screen_capture_enabled !== "function"
        )
      ) {
        target.querySelector("[data-live-share]").disabled = true;
        setStatus("This browser does not support screen capture. Voice still works; upload a screenshot for visual questions.", "error");
      }
      if (navigator.userActivation?.isActive) {
        startLiveActivitySession();
      }
    } else if (route === "settings") {
      target.innerHTML = `${heading("Settings", "Manage the current voice, search, memory, and AI provider preferences. Secret API keys remain on the server and are not displayed here.", "PREFERENCES")}
        <section class="module-card settings-module"><div class="settings-placeholder"></div></section>`;
      target.querySelector(".settings-placeholder").replaceWith(settingsPanel);
      settingsPanel.classList.add("open");
    } else if (route === "house-price") {
      target.innerHTML = `${heading("House Price", "Run a prediction using the existing local machine-learning model.", "LOCAL MODEL")}
        <section class="module-card"><form class="module-form" data-house-form><label>Area (square feet)<input name="size" type="number" min="1" step="1" required placeholder="1500"></label><label>Bedrooms<input name="bedrooms" type="number" min="1" step="1" required placeholder="3"></label><label>Bathrooms<input name="bathrooms" type="number" min="1" step="0.5" required placeholder="2"></label><button type="submit">Predict price</button></form><p class="module-status" role="status"></p><div class="house-price-result"></div></section>`;
    }

    const form = target.querySelector("[data-search-form]");
    if (form && bridge.pendingPrompt) form.elements.query.value = bridge.pendingPrompt;
    if (route === "voice" && bridge.pendingPrompt) {
      const transcript = target.querySelector(".voice-transcript");
      transcript.textContent = `Ready to speak: ${bridge.pendingPrompt}`;
      target.querySelector(".voice-controls").dataset.pendingSpeech = bridge.pendingPrompt;
    }
  }

  const root = document.getElementById("module-content");
  if (root) {
    root.addEventListener("submit", event => {
      const form = event.target;
      if (form.matches("[data-memory-form]")) {
        event.preventDefault();
        submitMemory(form);
      } else if (form.matches("[data-search-form]")) {
        event.preventDefault();
        runSearch(form);
      } else if (form.matches("[data-media-form]")) {
        event.preventDefault();
        submitMedia(form);
      } else if (form.matches("[data-document-ask]")) {
        event.preventDefault();
        askDocument(form);
      } else if (form.matches("[data-live-screenshot-form]")) {
        event.preventDefault();
        analyzeUploadedScreenshot(form);
      } else if (form.matches("[data-house-form]")) {
        event.preventDefault();
        submitHousePrice(form);
      }
    });
    root.addEventListener("click", event => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.hasAttribute("data-memory-export")) exportMemory();
      if (button.hasAttribute("data-live-start")) startLiveActivitySession();
      if (button.hasAttribute("data-live-stop-session")) stopLiveActivitySession();
      if (button.dataset.memoryEdit) {
        const data = root._visionMemory || {};
        const entry = (data.memories || []).find(item => item.id === button.dataset.memoryEdit);
        if (entry) memoryEditor(entry);
      }
      if (button.dataset.memoryDelete) deleteMemory(button.dataset.memoryDelete);
      if (button.hasAttribute("data-search-clear")) {
        renderSearchResults([]);
        setStatus("");
      }
      if (button.dataset.searchAgain) {
        const form = root.querySelector("[data-search-form]");
        if (form) runSearch(form, button.dataset.searchAgain);
      }
      if (button.hasAttribute("data-document-extract")) extractDocument(root.querySelector("[data-document-form]"), false);
      if (button.hasAttribute("data-document-summarize")) extractDocument(root.querySelector("[data-document-form]"), true);
      if (button.hasAttribute("data-save-pdf")) {
        saveGeneratedPdf(button.dataset.filename, button.dataset.url)
          .catch(error => setStatus(error.message, "error"));
      }
      if (button.hasAttribute("data-live-project")) renderWorkspace();
      if (button.hasAttribute("data-live-share")) startScreenSharing();
      if (button.hasAttribute("data-live-stop")) stopScreenSharing(true);
      if (button.hasAttribute("data-live-analyze")) analyzeCurrentScreen();
      if (button.hasAttribute("data-voice-listen")) window.VisionVoice?.listen();
      if (button.hasAttribute("data-voice-stop")) window.VisionVoice?.stopAudio();
      if (button.hasAttribute("data-voice-mute")) {
        const enabled = window.VisionVoice?.toggleMute();
        button.textContent = enabled ? "Mute replies" : "Unmute replies";
        button.setAttribute("aria-pressed", String(Boolean(enabled)));
      }
      if (button.hasAttribute("data-check-mic")) checkMicrophonePermission();
      if (button.hasAttribute("data-clear-memory")) clearSavedMemory();
      if (button.hasAttribute("data-clear-search-history")) {
        localStorage.removeItem("vision_search_history");
        renderSearchHistory();
        const status = root.querySelector("[data-permission-status]");
        if (status) {
          status.textContent = "Local search history cleared.";
          status.dataset.kind = "success";
        }
      }
      if (button.hasAttribute("data-motion-toggle")) {
        const enabled = !window.VisionMotionPreference();
        window.setVisionMotionPreference(enabled);
        button.textContent = enabled ? "Reduced motion ON" : "Reduced motion OFF";
        button.setAttribute("aria-pressed", String(enabled));
      }
    });
    root.addEventListener("input", event => {
      if (!event.target.matches("[data-voice-rate]")) return;
      localStorage.setItem("vision_voice_rate", event.target.value);
      const output = root.querySelector("[data-voice-rate-output]");
      output.value = `${event.target.value > 0 ? "+" : ""}${event.target.value}%`;
    });
    root.addEventListener("change", event => {
      if (event.target.matches("[data-voice-select]")) {
        if (event.target.value) {
          localStorage.setItem("vision_voice_id", event.target.value);
          localStorage.setItem("vision_voice_manual", "true");
        } else {
          localStorage.removeItem("vision_voice_id");
          localStorage.setItem("vision_voice_manual", "false");
        }
      }
    });
  }

  window.VisionModules = {
    render,
    setStatus,
    getActiveSession: () => activeSession,
    captureLiveScreenFrame,
    showLiveMessage(role, text) {
      const log = moduleContent()?.querySelector(".live-voice-transcript");
      if (!log) return;
      const message = document.createElement("p");
      message.className = `voice-transcript-message ${role}`;
      message.textContent = text;
      log.appendChild(message);
      log.scrollTop = log.scrollHeight;
    },
    showVoiceMessage(role, text) {
      const log = moduleContent()?.querySelector(".voice-transcript");
      if (!log) return;
      const message = document.createElement("p");
      message.className = `voice-transcript-message ${role}`;
      message.textContent = text;
      log.appendChild(message);
      log.scrollTop = log.scrollHeight;
    },
    setVoiceStatus(text, kind) {
      const status = moduleContent()?.querySelector(".module-status");
      if (status) {
        status.textContent = text;
        status.dataset.kind = kind || "";
      }
    },
    setEarthCleanup(cleanup) { earthCleanup.push(cleanup); },
    getModuleName: route => moduleNames[route] || "Vision"
  };
})();
