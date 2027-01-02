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
  let memoryScopeFilter = "";
  let memorySearchFilter = "";
  let memoryActiveOnly = false;
  let activeSession = "";
  let provider = "groq";
  let searchEnabled = true;
  let moduleRenderId = 0;
  let liveScreenStream = null;
  let desktopScreenCaptureEnabled = false;
  let liveScreenCleanup = null;
  let gesturePollTimer = null;
  let creativeRenderStatusUrl = "";
  const moduleContent = () => document.getElementById("module-content");

  function escapeHtml(value) {
    return String(value || "").replace(/[&<>"']/g, character => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[character]);
  }

  function isScreenControlRequest(text) {
    return /\b(click|double\s*click|right\s*click|type|type\s+text|press\s+(enter|tab|escape|esc)|scroll|drag|screen\s+click|screen\s+type)\b/i.test(text || "");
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
    if (button.hasAttribute("data-cancel-creative")) {
      if (!creativeRenderStatusUrl) {
        setStatus("No active local render job.", "error");
      } else {
        jsonRequest(creativeRenderStatusUrl, { method: "DELETE" })
          .then(() => {
            creativeRenderStatusUrl = "";
            setStatus("Creative render cancelled.", "success");
          })
          .catch(error => setStatus(error.message, "error"));
      }
    }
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
      const isActive = entry.active !== false;
      card.className = `memory-entry${isActive ? "" : " is-paused"}`;
      const title = document.createElement("strong");
      title.textContent = entry.title || "Saved memory";
      const scopeBadge = document.createElement("span");
      scopeBadge.className = "memory-scope-badge";
      scopeBadge.textContent = `${entry.scope || "USER_LONG_TERM"}${isActive ? "" : " · PAUSED"}`;
      title.appendChild(scopeBadge);
      const paragraph = document.createElement("p");
      paragraph.textContent = entry.content || "";
      const actions = document.createElement("div");
      actions.className = "module-row";
      actions.style.marginTop = "10px";
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "module-button secondary";
      toggle.dataset.memoryToggle = entry.id;
      toggle.dataset.memoryActive = String(isActive);
      toggle.textContent = isActive ? "Pause" : "Activate";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.dataset.memoryEdit = entry.id;
      edit.textContent = "Edit";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "module-button secondary";
      remove.dataset.memoryDelete = entry.id;
      remove.textContent = "Delete";
      actions.append(toggle, edit, remove);
      card.append(title, paragraph, actions);
      list.appendChild(card);
    });

    const hasMemory = Boolean(profileEntries.length || notes.length || memories.length);
    const empty = content.querySelector(".memory-empty");
    if (empty) empty.hidden = hasMemory;
    const exportButton = content.querySelector("[data-memory-export]");
    if (exportButton) exportButton.disabled = !hasMemory;
    const clearButton = content.querySelector("[data-clear-memory]");
    if (clearButton) clearButton.disabled = !hasMemory;
    content._visionMemory = data;
  }

  async function loadMemory() {
    const content = moduleContent();
    const saved = content.querySelector(".memory-saved");
    if (!saved) return;
    saved.textContent = "Loading saved memory…";
    try {
      const params = new URLSearchParams({ session_id: activeSession });
      if (memoryScopeFilter) params.set("scope", memoryScopeFilter);
      if (memorySearchFilter) params.set("q", memorySearchFilter);
      if (memoryActiveOnly) params.set("active_only", "true");
      const data = await jsonRequest(`/api/memory?${params.toString()}`);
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
    creativeRenderStatusUrl = statusUrl;
    const deadline = Date.now() + 10 * 60 * 1000;
    while (Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      const data = await jsonRequest(statusUrl);
      if (data.status === "completed" && data.video_url) {
        creativeRenderStatusUrl = "";
        result.replaceChildren();
        const video = document.createElement("video");
        video.controls = true;
        video.src = data.video_url;
        video.style.cssText = "width:min(100%,760px);border-radius:14px";
        result.appendChild(video);
        return;
      }
      if (data.status === "failed" || data.status === "not_found") {
        creativeRenderStatusUrl = "";
        throw new Error(data.error || "Video generation failed.");
      }
    }
    throw new Error("Video is taking too long. Check the Media page later.");
  }

  function renderCreativeImageResult(data, form, targetEl) {
    const res = data.result || {};
    const q = res.quality || {};
    const container = targetEl || moduleContent().querySelector(".media-result");
    if (!container) return;
    container.replaceChildren();

    const card = document.createElement("div");
    card.style.cssText = "display:grid;gap:10px;padding:12px;border-radius:12px;border:1px solid rgba(14,165,168,0.35);background:rgba(8,18,36,0.72)";

    const img = document.createElement("img");
    img.src = data.image || res.image_url;
    img.alt = "Generated image preview";
    img.style.cssText = "width:100%;max-height:540px;object-fit:contain;border-radius:10px;background:#040812";

    const meta = document.createElement("div");
    meta.style.cssText = "display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:12.5px;color:#b8d2ec";
    const chips = [
      `Engine V${res.engine_version || "3.0"}`,
      `${res.width || "?"} × ${res.height || "?"}`,
      String(res.format || "png").toUpperCase(),
      res.style_label || res.style || "Auto",
      `Method: ${res.method || "procedural"}`,
      q.quality_score !== undefined ? `Quality: ${q.quality_score}/100` : null,
    ].filter(Boolean);
    chips.forEach(label => {
      const chip = document.createElement("span");
      chip.className = "inspector-chip";
      chip.textContent = label;
      meta.appendChild(chip);
    });

    const note = document.createElement("div");
    note.style.cssText = "font-size:12px;color:#8aa7c4";
    note.textContent = res.capabilities?.local_ai_note || "Rendered locally by Vision V3 procedural compositing engine.";

    const actions = document.createElement("div");
    actions.className = "module-row";
    actions.style.cssText = "flex-wrap:wrap;gap:8px";

    const dl = document.createElement("a");
    dl.href = data.image || res.image_url;
    dl.download = res.filename || "vision-creative.png";
    dl.className = "module-button";
    dl.style.textDecoration = "none";
    dl.textContent = `Download ${String(res.format || "PNG").toUpperCase()}`;

    const regen = document.createElement("button");
    regen.type = "button";
    regen.className = "module-button secondary";
    regen.textContent = "Regenerate (New Variation)";
    regen.addEventListener("click", () => {
      if (form) submitMedia(form, Math.floor(Math.random() * 999999));
    });

    actions.append(dl, regen);
    card.append(img, meta, note, actions);
    container.appendChild(card);
  }

  async function submitMedia(form, customSeed = null) {
    const prompt = form.elements.prompt.value.trim();
    if (!prompt) {
      setStatus("Describe what you want to create.", "error");
      return;
    }
    loadingButton(form, true);
    const kind = form.elements.kind.value;
    const progressEl = moduleContent().querySelector("[data-creative-progress]");
    if (progressEl && kind === "image") {
      progressEl.hidden = false;
      progressEl.value = 25;
    }
    setStatus(kind === "image" ? "Rendering image with Vision V3 Cinematic Engine…" : "Queuing local video render…");
    try {
      if (kind === "image") {
        const payload = {
          prompt,
          style: form.elements.style?.value || "",
          method: form.elements.method?.value || "procedural",
          aspect_ratio: form.elements.aspect_ratio?.value || "16:9",
          resolution: form.elements.resolution?.value || "1080",
          format: form.elements.format?.value || "png"
        };
        if (customSeed !== null) payload.seed = customSeed;
        const data = await jsonRequest("/api/creative/image", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        if (progressEl) progressEl.value = 100;
        renderCreativeImageResult(data, form);
        setStatus(`Rendered ${data.result?.width} × ${data.result?.height} ${String(data.result?.format || "PNG").toUpperCase()} image.`, "success");
        return;
      }

      const data = await jsonRequest("/api/creative/video", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt,
          duration: Number(form.elements.duration?.value || 12),
          fps: Number(form.elements.fps?.value || 24),
          aspect_ratio: form.elements.aspect_ratio?.value || "16:9",
          resolution: form.elements.resolution?.value || "720"
        })
      });
      const result = moduleContent().querySelector(".media-result");
      if (data.job_id && result) {
        setStatus("Local video rendering queued.");
        await pollVideo(data.status_url, result);
      }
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
    const content = moduleContent();
    try {
      await jsonRequest(`/api/memory?session_id=${encodeURIComponent(activeSession)}`, {
        method: "DELETE"
      });
      editingMemoryId = "";
      const form = content.querySelector("[data-memory-form]");
      if (form) form.reset();
      const status = content.querySelector("[data-permission-status]");
      if (status) {
        status.textContent = "Saved memory cleared for this chat session.";
        status.dataset.kind = "success";
      }
      setStatus("Saved memory cleared.", "success");
      if (content.querySelector(".memory-list")) {
        await loadMemory();
      }
    } catch (error) {
      const status = content.querySelector("[data-permission-status]");
      if (status) {
        status.textContent = error.message;
        status.dataset.kind = "error";
      }
      setStatus(error.message, "error");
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
    const badge = moduleContent()?.querySelector("[data-live-voice-state]");
    if (startButton) startButton.disabled = true;
    if (badge) badge.textContent = "Starting…";

    const voiceTask = window.VisionVoice?.startLive
      ? window.VisionVoice.startLive()
      : Promise.reject(new Error("The Live microphone is not available."));
    const [voiceResult] = await Promise.allSettled([voiceTask]);

    if (renderId !== moduleRenderId) return false;
    if (startButton) startButton.disabled = false;
    if (voiceResult.status === "rejected" || voiceResult.value === false) {
      if (badge) badge.textContent = "Error";
      setStatus(
        voiceResult.status === "rejected"
          ? voiceResult.reason?.message || "The microphone could not start."
          : "The microphone could not start.",
        "error"
      );
      return false;
    }

    if (badge) badge.textContent = "Listening";
    setStatus("Voice Assistant is active. Speak in Hindi, English, or Hinglish.", "success");
    return true;
  }

  function stopLiveActivitySession() {
    window.VisionVoice?.stopLive?.();
    stopScreenSharing(false);
    const badge = moduleContent()?.querySelector("[data-live-voice-state]");
    if (badge) badge.textContent = "Stopped";
    setStatus("Voice Assistant stopped.");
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
    if (form.elements.scope) form.elements.scope.value = entry.scope || "USER_LONG_TERM";
    editingMemoryId = entry.id;
    form.querySelector('[type="submit"]').textContent = "Save changes";
    form.scrollIntoView({ behavior: "smooth", block: "center" });
    form.elements.title.focus();
  }

  async function submitMemory(form) {
    const entry = {
      title: form.elements.title.value.trim(),
      content: form.elements.content.value.trim(),
      scope: form.elements.scope ? form.elements.scope.value : "USER_LONG_TERM"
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

  async function toggleMemoryActive(id, currentlyActive) {
    try {
      await jsonRequest(`/api/memory?session_id=${encodeURIComponent(activeSession)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, active: !currentlyActive })
      });
      setStatus(!currentlyActive ? "Memory activated." : "Memory paused.", "success");
      await loadMemory();
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  async function runSandboxCheck(kind, input) {
    const out = moduleContent().querySelector("[data-sandbox-output]");
    if (!out) return;
    out.textContent = "Running sandbox check…";
    try {
      const payload = kind === "math"
        ? { expression: input }
        : kind === "json"
          ? { json: input }
          : { source: input };
      const data = await jsonRequest(`/api/sandbox/${kind}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      out.textContent = `${data.output} (${data.duration_ms} ms)`;
    } catch (error) {
      out.textContent = `Blocked / Error: ${error.message}`;
    }
  }

  async function generateStudioDocument(format) {
    const content = moduleContent();
    const promptEl = content.querySelector("[data-doc-gen-prompt]");
    const outBox = content.querySelector("[data-doc-gen-result]");
    const prompt = (promptEl?.value || "").trim();
    if (!prompt) {
      setStatus("Enter a topic or instructions to generate a document.", "error");
      return;
    }
    setStatus(`Generating ${format.toUpperCase()} document…`);
    if (outBox) outBox.textContent = `Creating ${format.toUpperCase()}…`;
    try {
      const data = await jsonRequest("/api/documents/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format, prompt, model: provider })
      });
      if (outBox) {
        outBox.innerHTML = "";
        const info = document.createElement("div");
        info.textContent = `Generated: ${data.filename}`;
        const dl = document.createElement("a");
        dl.href = data.download_url;
        dl.download = data.filename;
        dl.className = "module-button";
        dl.style.cssText = "display:inline-block;margin-top:8px";
        dl.textContent = `Download ${data.format.toUpperCase()}`;
        outBox.append(info, dl);
      }
      setStatus(`${format.toUpperCase()} generated and verified.`, "success");
    } catch (error) {
      if (outBox) outBox.textContent = error.message;
      setStatus(error.message, "error");
    }
  }

  async function loadProviderHealth() {
    const box = moduleContent().querySelector("[data-provider-health]");
    if (!box) return;
    try {
      const data = await jsonRequest("/api/providers/health");
      const providers = data.providers || {};
      box.innerHTML = Object.entries(providers).map(([name, info]) => {
        const badge = !info.configured ? "NOT CONFIGURED" : info.in_cooldown ? "COOLDOWN" : info.healthy ? "READY" : "DEGRADED";
        return `<div class="benchmark-case ${info.healthy ? "pass" : "fail"}"><div><strong>${escapeHtml(name.toUpperCase())}</strong><div style="opacity:.8">${escapeHtml(info.last_error || (info.configured ? "Configured" : "Set API key in .env.local"))}</div></div><span>${badge}</span></div>`;
      }).join("");
    } catch (err) {
      box.textContent = err.message;
    }
  }

  async function runBenchmarkSuite() {
    const box = moduleContent().querySelector("[data-benchmark-results]");
    if (!box) return;
    box.textContent = "Running self-diagnostic suite…";
    try {
      const data = await jsonRequest("/api/diagnostics/benchmark", { method: "POST" });
      const casesHtml = (data.cases || []).map(c => `
        <div class="benchmark-case ${c.passed ? "pass" : "fail"}">
          <div>
            <strong>${c.passed ? "PASS" : "FAIL"} · ${escapeHtml(c.name)}</strong>
            <div style="opacity:.8">${escapeHtml(c.category)} — ${escapeHtml(c.detail)}</div>
          </div>
          <span>${c.latency_ms} ms</span>
        </div>
      `).join("");
      box.innerHTML = `
        <div style="margin-bottom:6px"><strong>${data.passed_cases}/${data.total_cases} passed (${data.accuracy_percent}%)</strong> · ${data.total_latency_ms} ms total</div>
        ${casesHtml}
      `;
    } catch (error) {
      box.textContent = error.message;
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
      target.innerHTML = `${heading("Memory", "Review real saved preferences and learning notes. Add, scope, pause, edit, export, or delete memories stored for this chat session.", "PERSONAL CONTEXT")}
        <div class="module-grid">
          <section class="module-card"><h2>Save a memory</h2><form class="module-form" data-memory-form><label>Title<input name="title" maxlength="160" required placeholder="e.g. Preferred response language"></label><label>Scope<select name="scope"><option value="USER_LONG_TERM">USER_LONG_TERM</option><option value="PROJECT">PROJECT</option><option value="KNOWLEDGE_SOURCE">KNOWLEDGE_SOURCE</option><option value="CONVERSATION_TEMP">CONVERSATION_TEMP</option></select></label><label>Memory<textarea name="content" maxlength="10000" required placeholder="Enter a useful fact or preference"></textarea></label><button type="submit">Save memory</button></form></section>
          <section class="module-card"><div class="module-row" style="justify-content:space-between;flex-wrap:wrap;gap:8px"><h2>Saved context</h2><div class="module-row" style="gap:6px"><button class="module-button secondary" type="button" data-memory-export disabled>Export JSON</button><button class="module-button danger" type="button" data-clear-memory disabled>Clear memory</button></div></div><div class="memory-filter-bar"><select data-memory-scope-filter aria-label="Filter by scope"><option value="">All Scopes</option><option value="USER_LONG_TERM">USER_LONG_TERM</option><option value="PROJECT">PROJECT</option><option value="KNOWLEDGE_SOURCE">KNOWLEDGE_SOURCE</option><option value="CONVERSATION_TEMP">CONVERSATION_TEMP</option></select><input type="search" data-memory-search placeholder="Search memories…" aria-label="Search memories" style="max-width:190px"><label style="display:flex;align-items:center;gap:6px;font-size:12.5px"><input type="checkbox" data-memory-active-only> Active only</label></div><div class="memory-saved"></div><div class="memory-list"></div><div class="module-empty-state memory-empty" hidden><strong>No saved memories yet</strong><span>Vision will not invent saved context. Add a memory here or use Memory ON during chats to let it learn supported details.</span></div></section>
        </div><p class="module-status" role="status"></p>`;
      target.querySelector("[data-memory-scope-filter]").value = memoryScopeFilter;
      target.querySelector("[data-memory-search]").value = memorySearchFilter;
      target.querySelector("[data-memory-active-only]").checked = memoryActiveOnly;
      target.querySelector("[data-memory-scope-filter]").addEventListener("change", event => {
        memoryScopeFilter = event.target.value;
        loadMemory();
      });
      target.querySelector("[data-memory-search]").addEventListener("input", event => {
        memorySearchFilter = event.target.value.trim();
        loadMemory();
      });
      target.querySelector("[data-memory-active-only]").addEventListener("change", event => {
        memoryActiveOnly = event.target.checked;
        loadMemory();
      });
      loadMemory();
    } else if (route === "search") {
      target.innerHTML = `${heading("Search", "Search the web through the configured search service and inspect the returned source links.", "WEB KNOWLEDGE")}
        <section class="module-card"><form class="module-form" data-search-form><label for="module-search-query">Search query</label><input id="module-search-query" class="module-search-input" name="query" maxlength="500" required placeholder="Search a topic, source, or current question"><div class="module-row"><button type="submit">Search the web</button><button class="module-button secondary" type="button" data-search-clear>Clear results</button></div></form><p class="module-status" role="status"></p><div class="search-results"></div></section>
        <section class="module-card" style="margin-top:14px"><h2>Recent searches · this device</h2><div class="search-history"></div></section>`;
      renderSearchHistory();
    } else if (route === "media") {
      target.innerHTML = `${heading("Media Studio", "Create real local images and videos with procedural, SVG, Canvas and 3D-style rendering. External generation APIs are optional fallbacks, never the default.", "CREATE")}
        <div class="module-grid">
          <section class="module-card">
            <h2>Generate an image <span class="inspector-chip" style="margin-left:6px">V3 Engine</span></h2>
            <p>Multi-layer float32 HDR procedural compositing (NumPy, OpenCV, Pillow) with ACES tone mapping, reflections, atmospheric fog, and quality validation. No external API required.</p>
            <form class="module-form" data-media-form>
              <input type="hidden" name="kind" value="image">
              <label>Image description<textarea name="prompt" rows="3" required placeholder="Create a breathtaking futuristic Indian smart city in 2080 at night with purple-blue palette, elevated metro, vertical gardens, and glowing skyline reflections"></textarea></label>
              <div class="module-row" style="flex-wrap:wrap">
                <label>Style<select name="style">
                  <option value="">Auto-detect</option>
                  <option value="futuristic_scifi">Futuristic Sci-Fi</option>
                  <option value="cinematic_photorealistic">Cinematic Photorealistic (Stylized)</option>
                  <option value="3d_illustration">Professional 3D Illustration</option>
                  <option value="architectural_viz">Architectural Visualization</option>
                  <option value="luxury_product">Luxury Product Photography</option>
                  <option value="anime_stylized">Anime &amp; Stylized</option>
                  <option value="cyberpunk">Cyberpunk</option>
                  <option value="minimalist_vector">Minimalist Vector</option>
                  <option value="editorial_ad">Editorial &amp; Advertising</option>
                  <option value="abstract_digital">Abstract Digital Art</option>
                </select></label>
                <label>Method<select name="method"><option value="procedural">Procedural HDR</option><option value="svg">Vector SVG</option><option value="3d">3D-Style</option></select></label>
                <label>Aspect ratio<select name="aspect_ratio"><option value="16:9">16:9</option><option value="9:16">9:16</option><option value="1:1">1:1</option><option value="4:3">4:3</option></select></label>
                <label>Resolution<select name="resolution"><option value="1080">1080p (Full HD)</option><option value="720">720p (HD)</option><option value="4k">1440p (2K/4K)</option></select></label>
                <label>Format<select name="format"><option value="png">PNG</option><option value="jpg">JPG</option><option value="webp">WEBP</option><option value="svg">SVG</option></select></label>
              </div>
              <progress data-creative-progress value="0" max="100" hidden style="width:100%;height:6px"></progress>
              <button type="submit">Generate cinematic image</button>
            </form>
          </section>
          <section class="module-card">
            <h2>Generate a video</h2>
            <p>Creates real animated frames and an MP4 locally. No paid video API is required.</p>
            <form class="module-form" data-media-form>
              <input type="hidden" name="kind" value="video">
              <label>Video prompt<textarea name="prompt" required placeholder="A 12-second futuristic AI VISION technology advertisement"></textarea></label>
              <div class="module-row">
                <label>Duration<input name="duration" type="number" min="4" max="60" value="12"></label>
                <label>FPS<select name="fps"><option value="24">24 FPS</option><option value="30">30 FPS</option><option value="60">60 FPS</option></select></label>
                <label>Aspect ratio<select name="aspect_ratio"><option value="16:9">16:9</option><option value="9:16">9:16</option><option value="1:1">1:1</option></select></label>
                <label>Resolution<select name="resolution"><option value="720">720p</option><option value="1080">1080p</option></select></label>
              </div>
              <button type="submit">Generate local video</button>
              <button type="button" class="module-button secondary" data-cancel-creative>Cancel rendering</button>
            </form>
          </section>
        </div>
        <section class="module-card" style="margin-top:14px"><h2>Generation result</h2><p class="module-status" role="status"></p><div class="media-result"></div></section>`;
    } else if (route === "documents") {
      target.innerHTML = `${heading("Document Studio", "Generate Hindi/English PDF and Word (.docx) files, or upload PDF/DOCX documents for extraction, summaries, and Q&A.", "PDF & DOCX STUDIO")}
        <div class="module-grid">
          <section class="module-card">
            <h2>Generate Document</h2>
            <form class="module-form" data-doc-gen-form>
              <label>Topic or instructions (Hindi, English, or mixed)<textarea data-doc-gen-prompt rows="3" placeholder="e.g. Artificial Intelligence par Hindi aur English mein professional report banao"></textarea></label>
              <div class="module-row">
                <button type="button" data-doc-gen="pdf">Generate PDF</button>
                <button type="button" class="module-button secondary" data-doc-gen="docx">Generate DOCX</button>
              </div>
            </form>
            <div data-doc-gen-result style="margin-top:12px"></div>
          </section>
          <section class="module-card">
            <h2>Upload &amp; Analyse Document</h2>
            <form class="module-form" data-document-form><label>Choose PDF or DOCX<input type="file" name="file" accept=".pdf,.docx,.txt,.md,application/pdf,text/plain,text/markdown,application/vnd.openxmlformats-officedocument.wordprocessingml.document" required></label><div class="module-row"><button type="button" data-document-extract>Upload &amp; Extract</button><button type="button" class="module-button secondary" data-document-summarize>Create Summary PDF</button></div></form>
            <p class="module-status" role="status"></p><strong class="document-name"></strong><pre class="document-preview"></pre><a class="document-download module-button" hidden>Download summary PDF</a><button type="button" class="module-button secondary" data-save-pdf hidden>Save PDF as…</button>
          </section>
        </div>
        <section class="module-card" style="margin-top:14px">
          <h2>Ask or Analyse Uploaded Document</h2>
          <form class="module-form" data-document-ask>
            <label>Question<textarea name="question" maxlength="2000" required placeholder="Ask a question, request a chapter summary, or extract key Q&amp;As"></textarea></label>
            <div class="module-row">
              <button type="submit">Ask Vision</button>
              <button type="button" class="module-button secondary" data-doc-quick="Summarize this document clearly with page references and key takeaways.">Summarize</button>
              <button type="button" class="module-button secondary" data-doc-quick="Extract the most important questions and answers from this document with page references.">Important Q&amp;As</button>
            </div>
          </form>
          <div class="document-answer" style="margin-top:12px;color:#c5d9ee;white-space:pre-wrap"></div>
        </section>`;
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
      target.innerHTML = `${heading("Live Mode", "Choose Voice AI Assistant for continuous Hindi/English/Hinglish voice interaction, or Hand Gesture Cursor Control to move the cursor with your hand.", "TWO-MODE LIVE SYSTEM")}
        <div class="live-mode-tabs" role="tablist" aria-label="Live Modes">
          <button type="button" class="live-mode-tab active" role="tab" aria-selected="true" data-live-tab="voice">🎙 Mode 1: Voice AI Assistant</button>
          <button type="button" class="live-mode-tab" role="tab" aria-selected="false" data-live-tab="gesture">✋ Mode 2: Hand Gesture Cursor Control</button>
        </div>

        <section class="module-card" data-live-panel="voice">
          <div class="module-row" style="justify-content:space-between;align-items:center">
            <h2 style="margin:0">Voice AI Assistant</h2>
            <span class="live-state-pill" data-live-voice-state>Idle</span>
          </div>
          <p style="margin-top:8px">Speak in Hindi, English, or Hinglish. Vision listens continuously, transcribes live, executes verified commands, and speaks naturally. You can interrupt or stop anytime.</p>
          <div class="module-row">
            <button class="module-button" type="button" data-live-start>Start Voice Assistant</button>
            <button class="module-button secondary" type="button" data-live-pause>Pause / Resume</button>
            <button class="module-button secondary" type="button" data-live-interrupt>Interrupt Speech</button>
            <button class="module-button secondary" type="button" data-live-stop-session>Stop</button>
            <button class="module-button secondary" type="button" data-live-stop-automation>Emergency Stop</button>
          </div>
          <form class="module-form" data-live-command-form style="margin-top:12px"><label>Follow-up / typed Live command<div class="module-row"><input name="command" maxlength="2000" placeholder="e.g. Chrome kholo aur GitHub open karo" style="flex:1"><button type="submit">Run Command</button></div></label></form>
          <p class="module-status" role="status">Voice Assistant is idle. Click Start Voice Assistant to grant microphone permission.</p>
          <div class="live-screen-result" role="status"></div>
          <div class="live-voice-transcript" role="log" aria-live="polite"></div>
        </section>

        <section class="module-card" data-live-panel="gesture" hidden>
          <div class="module-row" style="justify-content:space-between;align-items:center">
            <h2 style="margin:0">Hand Gesture Cursor Control</h2>
            <span class="live-state-pill" data-gesture-badge>Inactive</span>
          </div>
          <p style="margin-top:8px">Control your cursor smoothly using local MediaPipe hand tracking (cursor positioning only, zero stored footage). Press <strong>Esc</strong> anytime for emergency stop.</p>
          <div class="module-row">
            <button class="module-button" type="button" data-gesture-start>Start Tracking</button>
            <button class="module-button secondary" type="button" data-gesture-stop disabled>Stop Tracking</button>
            <button class="module-button secondary" type="button" data-gesture-calibrate disabled>Calibrate Area</button>
            <label style="display:flex;align-items:center;gap:6px;font-size:12.5px"><input type="checkbox" data-gesture-commands-toggle checked> Full Gesture Commands</label>
          </div>
          <div class="module-grid" style="margin-top:12px">
            <label>Sensitivity <output data-gesture-sens-out>1.35</output><input type="range" min="0.6" max="2.5" step="0.05" value="1.35" data-gesture-sens></label>
            <label>Smoothing <output data-gesture-smooth-out>0.35</output><input type="range" min="0.1" max="0.85" step="0.05" value="0.35" data-gesture-smooth></label>
          </div>
          <div class="gesture-telemetry">
            <span class="inspector-chip" data-gesture-hand>Hand: Not detected</span>
            <span class="inspector-chip" data-gesture-recognized>Gesture: NONE (0%)</span>
            <span class="inspector-chip" data-gesture-command>Command: none</span>
            <span class="inspector-chip" data-gesture-exec>Status: Idle</span>
            <span class="inspector-chip" data-gesture-cursor>Cursor: 0, 0</span>
            <span class="inspector-chip" data-gesture-fps>FPS: 0 · 0 ms</span>
          </div>
          <div class="gesture-preview-box">
            <img data-gesture-feed alt="Hand gesture tracking camera preview" hidden>
            <span data-gesture-placeholder style="opacity:.75">Camera is off. Click Start Tracking to open webcam locally.</span>
          </div>
          <details style="margin-top:12px">
            <summary style="cursor:pointer;color:#7ee3ff;font-size:13px">Customize Gesture-to-Command Mapping</summary>
            <div data-gesture-mapping-list style="margin-top:8px;display:grid;gap:6px"></div>
          </details>
        </section>`;

      const stopGestureTracking = async () => {
        if (gesturePollTimer) {
          clearInterval(gesturePollTimer);
          gesturePollTimer = null;
        }
        const feed = target.querySelector("[data-gesture-feed]");
        const placeholder = target.querySelector("[data-gesture-placeholder]");
        if (feed) {
          feed.removeAttribute("src");
          feed.hidden = true;
        }
        if (placeholder) placeholder.hidden = false;
        try { await fetch("/live/gesture/stop", { method: "POST" }); } catch {}
      };

      const refreshGestureStatus = async () => {
        try {
          const st = await jsonRequest("/live/gesture/status");
          const badge = target.querySelector("[data-gesture-badge]");
          const handEl = target.querySelector("[data-gesture-hand]");
          const recEl = target.querySelector("[data-gesture-recognized]");
          const cmdEl = target.querySelector("[data-gesture-command]");
          const execEl = target.querySelector("[data-gesture-exec]");
          const curEl = target.querySelector("[data-gesture-cursor]");
          const fpsEl = target.querySelector("[data-gesture-fps]");
          const startBtn = target.querySelector("[data-gesture-start]");
          const stopBtn = target.querySelector("[data-gesture-stop]");
          const calBtn = target.querySelector("[data-gesture-calibrate]");
          if (badge) {
            badge.textContent = !st.active
              ? "Inactive"
              : st.paused
                ? "Paused (Open Palm to Resume)"
                : (st.feedback_label || "Tracking Active");
          }
          if (handEl) handEl.textContent = st.hand_detected ? `Hand: ${st.handedness || "Detected"}` : "Hand: Tracking Lost";
          if (recEl) recEl.textContent = `Gesture: ${st.recognized_gesture || "NONE"} (${Math.round((st.confidence || 0) * 100)}%)`;
          if (cmdEl) cmdEl.textContent = `Command: ${st.assigned_command || "none"}`;
          if (execEl) execEl.textContent = `Status: ${st.execution_status || "Idle"} · Clicks: ${st.click_count || 0}`;
          if (curEl) curEl.textContent = `Cursor: ${st.cursor_x}, ${st.cursor_y}`;
          if (fpsEl) fpsEl.textContent = `FPS: ${st.fps} · ${st.latency_ms || 0} ms`;
          if (startBtn) startBtn.disabled = Boolean(st.active);
          if (stopBtn) stopBtn.disabled = !st.active;
          if (calBtn) calBtn.disabled = !st.active;
          const mapBox = target.querySelector("[data-gesture-mapping-list]");
          if (mapBox && !mapBox.dataset.loaded && st.mapping) {
            mapBox.dataset.loaded = "true";
            const cmds = ["activate", "pause", "confirm", "cancel", "cursor_move", "scroll", "click", "double_click", "previous", "next", "none"];
            mapBox.innerHTML = Object.entries(st.mapping).map(([g, c]) => `
              <div class="module-row" style="justify-content:space-between">
                <span><strong>${escapeHtml(g)}</strong></span>
                <select data-map-gesture="${escapeHtml(g)}" style="max-width:170px">
                  ${cmds.map(opt => `<option value="${opt}"${opt === c ? " selected" : ""}>${opt}</option>`).join("")}
                </select>
              </div>
            `).join("");
            mapBox.querySelectorAll("[data-map-gesture]").forEach(sel => {
              sel.addEventListener("change", () => {
                jsonRequest("/live/gesture/mapping", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ [sel.dataset.mapGesture]: sel.value })
                }).then(() => setStatus("Gesture mapping updated.", "success"))
                  .catch(err => setStatus(err.message, "error"));
              });
            });
          }
        } catch {}
      };

      const onGestureEscape = event => {
        if (event.key === "Escape") {
          stopGestureTracking().then(refreshGestureStatus);
        }
      };
      window.addEventListener("keydown", onGestureEscape);

      target.querySelectorAll("[data-live-tab]").forEach(tab => {
        tab.addEventListener("click", () => {
          const chosen = tab.dataset.liveTab;
          target.querySelectorAll("[data-live-tab]").forEach(t => {
            const active = t.dataset.liveTab === chosen;
            t.classList.toggle("active", active);
            t.setAttribute("aria-selected", String(active));
          });
          target.querySelectorAll("[data-live-panel]").forEach(panel => {
            panel.hidden = panel.dataset.livePanel !== chosen;
          });
          if (chosen !== "gesture") {
            stopGestureTracking().then(refreshGestureStatus);
          } else {
            refreshGestureStatus();
          }
        });
      });

      const sensInput = target.querySelector("[data-gesture-sens]");
      const smoothInput = target.querySelector("[data-gesture-smooth]");
      const cmdToggle = target.querySelector("[data-gesture-commands-toggle]");
      const pushGestureSettings = () => {
        if (sensInput) target.querySelector("[data-gesture-sens-out]").textContent = sensInput.value;
        if (smoothInput) target.querySelector("[data-gesture-smooth-out]").textContent = smoothInput.value;
        jsonRequest("/live/gesture/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            sensitivity: sensInput ? Number(sensInput.value) : 1.35,
            smoothing: smoothInput ? Number(smoothInput.value) : 0.35,
            gestures_enabled: cmdToggle ? cmdToggle.checked : true
          })
        }).catch(() => {});
      };
      sensInput?.addEventListener("input", pushGestureSettings);
      smoothInput?.addEventListener("input", pushGestureSettings);
      cmdToggle?.addEventListener("change", pushGestureSettings);

      target.querySelector("[data-gesture-start]")?.addEventListener("click", async () => {
        const badge = target.querySelector("[data-gesture-badge]");
        const feed = target.querySelector("[data-gesture-feed]");
        const placeholder = target.querySelector("[data-gesture-placeholder]");
        if (badge) badge.textContent = "Starting Camera…";
        try {
          await jsonRequest("/live/gesture/start", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              sensitivity: sensInput ? Number(sensInput.value) : 1.35,
              smoothing: smoothInput ? Number(smoothInput.value) : 0.35,
              gestures_enabled: cmdToggle ? cmdToggle.checked : true
            })
          });
          if (feed) {
            feed.src = `/live/gesture/feed?t=${Date.now()}`;
            feed.hidden = false;
          }
          if (placeholder) placeholder.hidden = true;
          if (!gesturePollTimer) gesturePollTimer = setInterval(refreshGestureStatus, 500);
          refreshGestureStatus();
        } catch (err) {
          if (badge) badge.textContent = "Error";
          setStatus(err.message, "error");
        }
      });

      target.querySelector("[data-gesture-stop]")?.addEventListener("click", () => {
        stopGestureTracking().then(refreshGestureStatus);
      });
      target.querySelector("[data-gesture-calibrate]")?.addEventListener("click", () => {
        jsonRequest("/live/gesture/calibrate", { method: "POST" })
          .then(() => { setStatus("Hand gesture area calibrated.", "success"); refreshGestureStatus(); })
          .catch(err => setStatus(err.message, "error"));
      });

      let voicePaused = false;
      target.querySelector("[data-live-pause]")?.addEventListener("click", () => {
        voicePaused = !voicePaused;
        const badge = target.querySelector("[data-live-voice-state]");
        if (voicePaused) {
          window.VisionVoice?.stopLive?.();
          if (badge) badge.textContent = "Paused";
          setStatus("Voice Assistant paused.");
        } else {
          window.VisionVoice?.startLive?.();
          if (badge) badge.textContent = "Listening";
          setStatus("Voice Assistant resumed.", "success");
        }
      });
      target.querySelector("[data-live-interrupt]")?.addEventListener("click", () => {
        window.VisionVoice?.stopAudio?.();
        const badge = target.querySelector("[data-live-voice-state]");
        if (badge) badge.textContent = "Listening";
      });

      liveScreenCleanup = () => {
        window.removeEventListener("keydown", onGestureEscape);
        window.VisionVoice?.stopLive?.();
        stopScreenSharing(false);
        stopGestureTracking();
      };
    } else if (route === "settings") {
      target.innerHTML = `${heading("Settings", "Manage the current voice, search, memory, agent orchestration, and AI provider preferences. Secret API keys remain on the server and are not displayed here.", "PREFERENCES")}
        <section class="module-card settings-module"><div class="settings-placeholder"></div></section>
        <div class="module-grid" style="margin-top:14px">
          <section class="module-card">
            <h2>Safe Deterministic Tool Sandbox</h2>
            <p>Verify arithmetic expressions, strict JSON payloads, and code snippets without unsafe eval.</p>
            <div class="module-form">
              <label>Input<textarea data-sandbox-input rows="3">(2 + 3) * sqrt(144) - 8 / 2</textarea></label>
              <div class="module-row">
                <button type="button" data-sandbox-run="math">Evaluate Math</button>
                <button type="button" class="module-button secondary" data-sandbox-run="json">Validate JSON</button>
                <button type="button" class="module-button secondary" data-sandbox-run="code">Analyze Code</button>
              </div>
              <div class="sandbox-output" data-sandbox-output>Ready.</div>
            </div>
          </section>
          <section class="module-card">
            <h2>Self-Diagnostic Benchmark Runner</h2>
            <p>Run deterministic checks across agent routing, sandbox safety, JSON validation, and long-context RAG retrieval.</p>
            <button type="button" data-run-benchmark>Run Core Diagnostics</button>
            <div data-benchmark-results style="margin-top:10px"></div>
          </section>
          <section class="module-card">
            <h2>Free-Tier AI Provider Health</h2>
            <p>Live status of Groq (primary) and Google Gemini (fallback &amp; vision).</p>
            <div data-provider-health>Loading provider status…</div>
          </section>
        </div>`;
      target.querySelector(".settings-placeholder").replaceWith(settingsPanel);
      settingsPanel.classList.remove("open");
      loadProviderHealth();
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
      } else if (form.matches("[data-live-command-form]")) {
        event.preventDefault();
        const cmdInput = form.elements.command;
        const text = (cmdInput?.value || "").trim();
        if (!text) return;
        const screenControl = isScreenControlRequest(text);
        if (screenControl && !desktopScreenCaptureEnabled) {
          setStatus("Start desktop Screen Observation before asking Vision to control a screen target.", "error");
          return;
        }
        setStatus("Running Live command…");
        jsonRequest("/live/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text,
            session_id: activeSession,
            model: provider,
            screen_control: screenControl
          })
        }).then(data => {
          const out = root.querySelector(".live-screen-result");
          if (out) out.textContent = data.reply || "Done.";
          setStatus(data.requires_confirmation ? "Confirmation required." : "Live command finished.", "success");
          if (cmdInput) cmdInput.value = "";
        }).catch(err => setStatus(err.message, "error"));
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
      if (button.hasAttribute("data-live-stop-automation")) {
        jsonRequest("/live/stop", { method: "POST" })
          .then(data => setStatus(data.reply || "Live automation stopped.", "success"))
          .catch(err => setStatus(err.message, "error"));
      }
      if (button.dataset.memoryEdit) {
        const data = root._visionMemory || {};
        const entry = (data.memories || []).find(item => item.id === button.dataset.memoryEdit);
        if (entry) memoryEditor(entry);
      }
      if (button.dataset.memoryToggle) {
        toggleMemoryActive(button.dataset.memoryToggle, button.dataset.memoryActive === "true");
      }
      if (button.dataset.sandboxRun) {
        const inputEl = root.querySelector("[data-sandbox-input]");
        runSandboxCheck(button.dataset.sandboxRun, inputEl ? inputEl.value : "");
      }
      if (button.dataset.docGen) {
        generateStudioDocument(button.dataset.docGen);
      }
      if (button.dataset.docQuick) {
        const askForm = root.querySelector("[data-document-ask]");
        if (askForm && askForm.elements.question) {
          askForm.elements.question.value = button.dataset.docQuick;
          askDocument(askForm);
        }
      }
      if (button.hasAttribute("data-run-benchmark")) {
        runBenchmarkSuite();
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
    isScreenControlRequest,
    isDesktopScreenControlEnabled: () => desktopScreenCaptureEnabled,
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
    setLiveVoiceState(label) {
      const badge = moduleContent()?.querySelector("[data-live-voice-state]");
      if (badge) badge.textContent = label;
    },
    setEarthCleanup(cleanup) { earthCleanup.push(cleanup); },
    getModuleName: route => moduleNames[route] || "Vision"
  };
})();
