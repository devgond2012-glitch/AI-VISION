(function () {
  "use strict";

  const MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js";
  const KATEX_CSS_CDN = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css";
  const KATEX_JS_CDN = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js";

  let mermaidPromise = null;
  let katexPromise = null;
  let mermaidCounter = 0;

  function loadMermaid() {
    if (window.mermaid) return Promise.resolve(window.mermaid);
    if (mermaidPromise) return mermaidPromise;
    mermaidPromise = new Promise((resolve) => {
      const s = document.createElement("script");
      s.src = MERMAID_CDN;
      s.async = true;
      s.onload = () => {
        if (window.mermaid) {
          window.mermaid.initialize({
            startOnLoad: false,
            theme: "dark",
            securityLevel: "strict",
          });
        }
        resolve(window.mermaid || null);
      };
      s.onerror = () => resolve(null);
      document.head.appendChild(s);
    });
    return mermaidPromise;
  }

  function loadKaTeX() {
    if (window.katex) return Promise.resolve(window.katex);
    if (katexPromise) return katexPromise;
    katexPromise = new Promise((resolve) => {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = KATEX_CSS_CDN;
      document.head.appendChild(link);

      const s = document.createElement("script");
      s.src = KATEX_JS_CDN;
      s.async = true;
      s.onload = () => resolve(window.katex || null);
      s.onerror = () => resolve(null);
      document.head.appendChild(s);
    });
    return katexPromise;
  }

  function renderInteractiveChart(container, spec) {
    const labels = Array.isArray(spec.labels) ? spec.labels : [];
    const values = Array.isArray(spec.values) ? spec.values.map(Number) : [];
    if (!labels.length || !values.length) return;

    const card = document.createElement("div");
    card.className = "vision-chart-card";
    const title = document.createElement("div");
    title.className = "vision-chart-title";
    title.textContent = spec.title || "Interactive Data Chart";
    card.appendChild(title);

    const w = 480;
    const h = 210;
    const pad = 34;
    const maxVal = Math.max(...values, 1);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.setAttribute("class", "vision-chart-svg");

    const chartType = String(spec.type || "bar").toLowerCase();
    if (chartType === "line") {
      const points = values.map((v, i) => {
        const x = pad + (i / Math.max(1, values.length - 1)) * (w - pad * 2);
        const y = h - pad - (v / maxVal) * (h - pad * 2);
        return `${x},${y}`;
      });
      const poly = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
      poly.setAttribute("fill", "none");
      poly.setAttribute("stroke", "#22d3ee");
      poly.setAttribute("stroke-width", "3");
      poly.setAttribute("points", points.join(" "));
      svg.appendChild(poly);

      values.forEach((v, i) => {
        const x = pad + (i / Math.max(1, values.length - 1)) * (w - pad * 2);
        const y = h - pad - (v / maxVal) * (h - pad * 2);
        const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        dot.setAttribute("cx", String(x));
        dot.setAttribute("cy", String(y));
        dot.setAttribute("r", "4.5");
        dot.setAttribute("fill", "#38bdf8");
        const tip = document.createElementNS("http://www.w3.org/2000/svg", "title");
        tip.textContent = `${labels[i] || i}: ${v}`;
        dot.appendChild(tip);
        svg.appendChild(dot);
      });
    } else {
      const barW = Math.max(14, (w - pad * 2) / values.length - 10);
      values.forEach((v, i) => {
        const bh = Math.max(4, (v / maxVal) * (h - pad * 2));
        const x = pad + i * ((w - pad * 2) / values.length) + 4;
        const y = h - pad - bh;
        const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        rect.setAttribute("x", String(x));
        rect.setAttribute("y", String(y));
        rect.setAttribute("width", String(barW));
        rect.setAttribute("height", String(bh));
        rect.setAttribute("rx", "4");
        rect.setAttribute("fill", "#0ea5e9");
        const tip = document.createElementNS("http://www.w3.org/2000/svg", "title");
        tip.textContent = `${labels[i] || i}: ${v}`;
        rect.appendChild(tip);
        svg.appendChild(rect);

        const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
        lbl.setAttribute("x", String(x + barW / 2));
        lbl.setAttribute("y", String(h - 10));
        lbl.setAttribute("text-anchor", "middle");
        lbl.setAttribute("fill", "#94a3b8");
        lbl.setAttribute("font-size", "10");
        lbl.textContent = String(labels[i] || "").slice(0, 10);
        svg.appendChild(lbl);
      });
    }

    card.appendChild(svg);
    container.replaceWith(card);
  }

  async function enhanceContainer(container, brainMeta) {
    if (!container) return;

    // 1. Render Mermaid diagrams
    const codeBlocks = Array.from(container.querySelectorAll(".vision-code-block"));
    for (const block of codeBlocks) {
      const lang = (block.querySelector(".vision-code-lang")?.textContent || "").trim().toLowerCase();
      const rawCode = block.querySelector("pre code")?.textContent || "";
      if (!rawCode.trim()) continue;

      if (lang === "mermaid") {
        const mermaid = await loadMermaid();
        if (mermaid) {
          const diagramWrap = document.createElement("div");
          diagramWrap.className = "vision-mermaid-card";
          const hdr = document.createElement("div");
          hdr.className = "vision-code-header";
          hdr.innerHTML = `<span class="vision-code-lang">Interactive Diagram</span>`;
          const body = document.createElement("div");
          body.className = "vision-mermaid-body";
          try {
            const id = `vision-mermaid-${++mermaidCounter}`;
            const { svg } = await mermaid.render(id, rawCode);
            body.innerHTML = svg;
            diagramWrap.append(hdr, body);
            block.replaceWith(diagramWrap);
          } catch {
            // Keep clean code block fallback if Mermaid syntax was incomplete
          }
        }
      } else if (lang === "vision-chart") {
        try {
          const spec = JSON.parse(rawCode);
          renderInteractiveChart(block, spec);
        } catch {
          // Keep code block fallback
        }
      }
    }

    // 2. Render Math blocks via KaTeX when available
    const mathBlocks = Array.from(container.querySelectorAll(".vision-math-block"));
    if (mathBlocks.length) {
      const katex = await loadKaTeX();
      if (katex) {
        for (const el of mathBlocks) {
          if (el.dataset.katexDone) continue;
          const expr = el.textContent || "";
          try {
            katex.render(expr, el, { displayMode: true, throwOnError: false });
            el.dataset.katexDone = "1";
          } catch {
            // Leave raw text
          }
        }
      }
    }

    // 3. Lazy-mount 3D Interactive Scene if matched by Artificial Brain
    if (brainMeta && brainMeta.scene_3d && window.Vision3DEngine && !container.querySelector(".vision-3d-host")) {
      const host = document.createElement("div");
      host.className = "vision-3d-host";
      host.innerHTML = `<div class="vision-3d-loading">Loading interactive 3D model: ${brainMeta.scene_3d.title}...</div>`;
      container.appendChild(host);

      const mountNow = () => {
        if (host.dataset.mounted) return;
        host.dataset.mounted = "1";
        window.Vision3DEngine.mountScene(host, brainMeta.scene_3d);
      };

      if ("IntersectionObserver" in window) {
        const obs = new IntersectionObserver((entries) => {
          if (entries.some(e => e.isIntersecting)) {
            obs.disconnect();
            mountNow();
          }
        }, { threshold: 0.05 });
        obs.observe(host);
      } else {
        mountNow();
      }
    }
  }

  window.VisionRichRenderer = {
    enhanceContainer,
  };
})();
