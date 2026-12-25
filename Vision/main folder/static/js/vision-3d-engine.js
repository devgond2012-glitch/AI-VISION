(function () {
  "use strict";

  const THREE_CDN = "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js";
  let threeLoadPromise = null;

  function loadThreeJS() {
    if (window.THREE) return Promise.resolve(window.THREE);
    if (threeLoadPromise) return threeLoadPromise;
    threeLoadPromise = new Promise((resolve) => {
      const script = document.createElement("script");
      script.src = THREE_CDN;
      script.async = true;
      script.onload = () => resolve(window.THREE || null);
      script.onerror = () => resolve(null);
      document.head.appendChild(script);
    });
    return threeLoadPromise;
  }

  function hasWebGL() {
    try {
      const canvas = document.createElement("canvas");
      return Boolean(
        window.WebGLRenderingContext &&
        (canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
      );
    } catch {
      return false;
    }
  }

  function createSceneUI(container, sceneSpec) {
    container.replaceChildren();
    container.className = "vision-3d-card";

    const header = document.createElement("div");
    header.className = "vision-3d-header";
    const titleWrap = document.createElement("div");
    const badge = document.createElement("span");
    badge.className = "vision-3d-badge";
    badge.textContent = `3D · ${sceneSpec.domain || "Interactive Model"}`;
    const title = document.createElement("strong");
    title.className = "vision-3d-title";
    title.textContent = sceneSpec.title || "Interactive 3D Learning";
    titleWrap.append(badge, title);

    const controls = document.createElement("div");
    controls.className = "vision-3d-controls";

    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "vision-3d-btn";
    playBtn.textContent = "⏸ Pause";

    const labelsBtn = document.createElement("button");
    labelsBtn.type = "button";
    labelsBtn.className = "vision-3d-btn active";
    labelsBtn.textContent = "🏷 Labels";

    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "vision-3d-btn";
    resetBtn.textContent = "↺ Reset";

    controls.append(playBtn, labelsBtn, resetBtn);
    header.append(titleWrap, controls);

    const stage = document.createElement("div");
    stage.className = "vision-3d-stage";
    const labelOverlay = document.createElement("div");
    labelOverlay.className = "vision-3d-labels";
    stage.appendChild(labelOverlay);

    const hotspots = Array.isArray(sceneSpec.hotspots) ? sceneSpec.hotspots : [];
    const hotspotBar = document.createElement("div");
    hotspotBar.className = "vision-3d-hotspots";

    const explanationBox = document.createElement("div");
    explanationBox.className = "vision-3d-explanation";
    explanationBox.textContent = sceneSpec.description || "Drag to rotate, scroll to zoom, right-drag to pan.";

    const footer = document.createElement("div");
    footer.className = "vision-3d-footer";
    footer.textContent = sceneSpec.disclaimer || "Simplified educational model.";

    container.append(header, stage, hotspotBar, explanationBox, footer);

    return {
      playBtn,
      labelsBtn,
      resetBtn,
      stage,
      labelOverlay,
      hotspotBar,
      explanationBox,
      hotspots,
    };
  }

  function buildThreeScene(THREE, sceneId, group) {
    const labels = [];
    const animators = [];

    if (sceneId === "solar_system") {
      const sunGeo = new THREE.SphereGeometry(1.1, 28, 28);
      const sunMat = new THREE.MeshBasicMaterial({ color: 0xffb833 });
      const sun = new THREE.Mesh(sunGeo, sunMat);
      group.add(sun);
      labels.push({ obj: sun, text: "Sun", step: 1 });

      const planets = [
        { name: "Mercury", r: 1.9, size: 0.14, color: 0xaab2bd, speed: 1.6, step: 2 },
        { name: "Venus", r: 2.5, size: 0.22, color: 0xe6b873, speed: 1.15, step: 2 },
        { name: "Earth", r: 3.3, size: 0.26, color: 0x38bdf8, speed: 0.9, step: 3 },
        { name: "Mars", r: 4.1, size: 0.19, color: 0xef6c4d, speed: 0.72, step: 2 },
        { name: "Jupiter", r: 5.3, size: 0.52, color: 0xd9a066, speed: 0.45, step: 4 },
        { name: "Saturn", r: 6.6, size: 0.44, color: 0xe8d089, speed: 0.32, step: 4 },
      ];
      planets.forEach((p, idx) => {
        const orbitGeo = new THREE.RingGeometry(p.r - 0.02, p.r + 0.02, 64);
        const orbitMat = new THREE.MeshBasicMaterial({ color: 0x1e4d6b, side: THREE.DoubleSide, transparent: true, opacity: 0.5 });
        const orbit = new THREE.Mesh(orbitGeo, orbitMat);
        orbit.rotation.x = Math.PI / 2;
        group.add(orbit);

        const mesh = new THREE.Mesh(
          new THREE.SphereGeometry(p.size, 20, 20),
          new THREE.MeshStandardMaterial({ color: p.color, roughness: 0.55 })
        );
        group.add(mesh);
        labels.push({ obj: mesh, text: p.name, step: p.step });
        animators.push((t) => {
          const angle = t * p.speed + idx * 1.1;
          mesh.position.set(Math.cos(angle) * p.r, 0, Math.sin(angle) * p.r);
          mesh.rotation.y = t * 1.2;
        });
      });
    } else if (sceneId === "atom_molecule") {
      const oxygen = new THREE.Mesh(
        new THREE.SphereGeometry(0.75, 24, 24),
        new THREE.MeshStandardMaterial({ color: 0xef4444, roughness: 0.35 })
      );
      group.add(oxygen);
      labels.push({ obj: oxygen, text: "Oxygen (O)", step: 1 });

      const angleRad = (104.5 * Math.PI) / 360;
      const dist = 2.0;
      const hPositions = [
        new THREE.Vector3(Math.sin(angleRad) * dist, -Math.cos(angleRad) * dist, 0),
        new THREE.Vector3(-Math.sin(angleRad) * dist, -Math.cos(angleRad) * dist, 0),
      ];
      hPositions.forEach((pos, idx) => {
        const hMesh = new THREE.Mesh(
          new THREE.SphereGeometry(0.45, 20, 20),
          new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.35 })
        );
        hMesh.position.copy(pos);
        group.add(hMesh);
        labels.push({ obj: hMesh, text: `Hydrogen ${idx + 1}`, step: 3 });

        const bondGeo = new THREE.CylinderGeometry(0.08, 0.08, dist, 12);
        const bond = new THREE.Mesh(bondGeo, new THREE.MeshStandardMaterial({ color: 0x94a3b8 }));
        bond.position.copy(pos.clone().multiplyScalar(0.5));
        bond.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), pos.clone().normalize());
        group.add(bond);
      });

      const electrons = [];
      for (let i = 0; i < 4; i++) {
        const e = new THREE.Mesh(
          new THREE.SphereGeometry(0.11, 12, 12),
          new THREE.MeshBasicMaterial({ color: 0x22d3ee })
        );
        group.add(e);
        electrons.push({ mesh: e, r: i < 2 ? 1.35 : 2.35, phase: i * 1.57, tilt: i % 2 === 0 ? 0.5 : -0.6 });
      }
      labels.push({ obj: electrons[2].mesh, text: "Valence e⁻", step: 2 });
      animators.push((t) => {
        electrons.forEach((e) => {
          const a = t * 2.2 + e.phase;
          e.mesh.position.set(
            Math.cos(a) * e.r,
            Math.sin(a) * Math.sin(e.tilt) * e.r,
            Math.sin(a) * Math.cos(e.tilt) * e.r
          );
        });
      });
    } else if (sceneId === "cell_biology") {
      const membrane = new THREE.Mesh(
        new THREE.SphereGeometry(2.6, 28, 28),
        new THREE.MeshStandardMaterial({ color: 0x0ea5e9, transparent: true, opacity: 0.22, wireframe: false })
      );
      group.add(membrane);
      labels.push({ obj: membrane, text: "Membrane", step: 1 });

      const nucleus = new THREE.Mesh(
        new THREE.SphereGeometry(0.85, 24, 24),
        new THREE.MeshStandardMaterial({ color: 0x8b5cf6, roughness: 0.4 })
      );
      group.add(nucleus);
      labels.push({ obj: nucleus, text: "Nucleus (DNA)", step: 2 });

      const mitoOffsets = [[1.4, 0.5, 0.6], [-1.3, -0.6, 0.8], [0.5, -1.2, -1.1]];
      mitoOffsets.forEach((pos, idx) => {
        const mito = new THREE.Mesh(
          new THREE.CapsuleGeometry(0.24, 0.55, 8, 16),
          new THREE.MeshStandardMaterial({ color: 0xf97316, roughness: 0.45 })
        );
        mito.position.set(pos[0], pos[1], pos[2]);
        mito.rotation.set(idx, idx * 0.8, 0.4);
        group.add(mito);
        if (idx === 0) labels.push({ obj: mito, text: "Mitochondria", step: 3 });
        animators.push((t) => {
          mito.position.y = pos[1] + Math.sin(t * 1.6 + idx) * 0.14;
        });
      });
    } else if (sceneId === "physics_wave") {
      const spheres = [];
      const count = 24;
      for (let i = 0; i < count; i++) {
        const s = new THREE.Mesh(
          new THREE.SphereGeometry(0.16, 16, 16),
          new THREE.MeshStandardMaterial({ color: 0x22d3ee, emissive: 0x083344 })
        );
        const x = (i - count / 2) * 0.36;
        s.position.set(x, 0, 0);
        group.add(s);
        spheres.push({ mesh: s, x, idx: i });
      }
      labels.push({ obj: spheres[6].mesh, text: "Crest / Amplitude", step: 1 });
      labels.push({ obj: spheres[18].mesh, text: "Wavelength (λ)", step: 3 });
      animators.push((t) => {
        spheres.forEach((item) => {
          item.mesh.position.y = Math.sin(item.x * 1.3 - t * 3.0) * 1.15;
        });
      });
    } else if (sceneId === "mechanical_gear") {
      function makeGear(radius, teeth, color) {
        const gearGroup = new THREE.Group();
        const body = new THREE.Mesh(
          new THREE.CylinderGeometry(radius, radius, 0.38, 28),
          new THREE.MeshStandardMaterial({ color, metalness: 0.55, roughness: 0.35 })
        );
        body.rotation.x = Math.PI / 2;
        gearGroup.add(body);
        for (let i = 0; i < teeth; i++) {
          const tooth = new THREE.Mesh(
            new THREE.BoxGeometry(0.24, 0.36, 0.36),
            new THREE.MeshStandardMaterial({ color, metalness: 0.55, roughness: 0.35 })
          );
          const a = (i / teeth) * Math.PI * 2;
          tooth.position.set(Math.cos(a) * (radius + 0.14), Math.sin(a) * (radius + 0.14), 0);
          tooth.rotation.z = a;
          gearGroup.add(tooth);
        }
        return gearGroup;
      }
      const g1 = makeGear(1.0, 10, 0x38bdf8);
      g1.position.set(-1.35, 0, 0);
      const g2 = makeGear(1.6, 16, 0xf59e0b);
      g2.position.set(1.45, 0, 0);
      group.add(g1, g2);
      labels.push({ obj: g1, text: "Driver (10T)", step: 1 });
      labels.push({ obj: g2, text: "Driven (16T)", step: 3 });
      animators.push((t) => {
        g1.rotation.z = t * 1.6;
        g2.rotation.z = -t * 1.0 + 0.19;
      });
    } else {
      // network_arch
      const nodes = [
        { name: "Client", pos: [-3.2, 0.6, 0], color: 0x38bdf8, step: 1 },
        { name: "Gateway", pos: [-1.1, 0.2, 0], color: 0xa855f7, step: 2 },
        { name: "API Nodes", pos: [1.1, 0.8, -0.8], color: 0x10b981, step: 3 },
        { name: "Cache / DB", pos: [3.1, -0.3, 0.4], color: 0xf59e0b, step: 4 },
      ];
      nodes.forEach((n, idx) => {
        const box = new THREE.Mesh(
          new THREE.BoxGeometry(0.9, 0.9, 0.9),
          new THREE.MeshStandardMaterial({ color: n.color, roughness: 0.35 })
        );
        box.position.set(...n.pos);
        group.add(box);
        labels.push({ obj: box, text: n.name, step: n.step });
        if (idx > 0) {
          const prev = new THREE.Vector3(...nodes[idx - 1].pos);
          const curr = new THREE.Vector3(...n.pos);
          const diff = curr.clone().sub(prev);
          const link = new THREE.Mesh(
            new THREE.CylinderGeometry(0.05, 0.05, diff.length(), 8),
            new THREE.MeshBasicMaterial({ color: 0x334155 })
          );
          link.position.copy(prev.clone().add(curr).multiplyScalar(0.5));
          link.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), diff.clone().normalize());
          group.add(link);
        }
      });
      const packet = new THREE.Mesh(
        new THREE.SphereGeometry(0.18, 16, 16),
        new THREE.MeshBasicMaterial({ color: 0x22d3ee })
      );
      group.add(packet);
      animators.push((t) => {
        const p = (t * 0.45) % 3;
        const idx = Math.floor(p);
        const frac = p - idx;
        const a = new THREE.Vector3(...nodes[idx].pos);
        const b = new THREE.Vector3(...nodes[idx + 1].pos);
        packet.position.lerpVectors(a, b, frac);
      });
    }

    return { labels, animators };
  }

  function mount2DFallback(ui, sceneSpec) {
    const canvas = document.createElement("canvas");
    canvas.className = "vision-3d-canvas";
    ui.stage.insertBefore(canvas, ui.labelOverlay);
    const ctx = canvas.getContext("2d");
    let playing = true;
    let showLabels = true;
    let activeStep = 1;
    let t = 0;
    let rafId = null;

    function resize() {
      const w = ui.stage.clientWidth || 520;
      const h = ui.stage.clientHeight || 280;
      canvas.width = w;
      canvas.height = h;
    }
    resize();

    function draw() {
      if (playing) t += 0.02;
      const w = canvas.width;
      const h = canvas.height;
      const cx = w / 2;
      const cy = h / 2;
      ctx.clearRect(0, 0, w, h);

      ctx.fillStyle = "#06111c";
      ctx.fillRect(0, 0, w, h);

      // Draw clean 2D procedural diagram for the scene
      ctx.strokeStyle = "rgba(56, 189, 248, 0.25)";
      ctx.lineWidth = 1.5;

      if (sceneSpec.id === "solar_system") {
        ctx.fillStyle = "#ffb833";
        ctx.beginPath();
        ctx.arc(cx, cy, 18, 0, Math.PI * 2);
        ctx.fill();
        [45, 72, 102, 130].forEach((r, i) => {
          ctx.beginPath();
          ctx.arc(cx, cy, r, 0, Math.PI * 2);
          ctx.stroke();
          const a = t * (1.2 - i * 0.22) + i;
          ctx.fillStyle = ["#aab2bd", "#e6b873", "#38bdf8", "#ef6c4d"][i];
          ctx.beginPath();
          ctx.arc(cx + Math.cos(a) * r, cy + Math.sin(a) * r, 5 + (i === 2 ? 2 : 0), 0, Math.PI * 2);
          ctx.fill();
        });
      } else if (sceneSpec.id === "physics_wave") {
        ctx.strokeStyle = "#22d3ee";
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        for (let x = 20; x < w - 20; x += 4) {
          const y = cy + Math.sin((x * 0.03) - t * 3) * 48;
          if (x === 20) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      } else {
        // Generic procedural node/orbit visualization
        const count = Math.max(3, ui.hotspots.length || 4);
        for (let i = 0; i < count; i++) {
          const a = (i / count) * Math.PI * 2 + t * 0.35;
          const x = cx + Math.cos(a) * 85;
          const y = cy + Math.sin(a) * 60;
          ctx.strokeStyle = "rgba(34, 211, 238, 0.35)";
          ctx.beginPath();
          ctx.moveTo(cx, cy);
          ctx.lineTo(x, y);
          ctx.stroke();
          ctx.fillStyle = activeStep === i + 1 ? "#22d3ee" : "#38bdf8";
          ctx.beginPath();
          ctx.arc(x, y, 12, 0, Math.PI * 2);
          ctx.fill();
          if (showLabels && ui.hotspots[i]) {
            ctx.fillStyle = "#e2e8f0";
            ctx.font = "11px Inter, sans-serif";
            ctx.fillText(ui.hotspots[i].label, x - 24, y - 16);
          }
        }
      }
      rafId = requestAnimationFrame(draw);
    }
    rafId = requestAnimationFrame(draw);

    ui.playBtn.addEventListener("click", () => {
      playing = !playing;
      ui.playBtn.textContent = playing ? "⏸ Pause" : "▶ Play";
    });
    ui.labelsBtn.addEventListener("click", () => {
      showLabels = !showLabels;
      ui.labelsBtn.classList.toggle("active", showLabels);
    });
    ui.resetBtn.addEventListener("click", () => { t = 0; });

    ui.hotspots.forEach((h, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vision-3d-hotspot-btn";
      btn.textContent = `${h.step || idx + 1}. ${h.label}`;
      btn.addEventListener("click", () => {
        activeStep = h.step || idx + 1;
        ui.hotspotBar.querySelectorAll("button").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        ui.explanationBox.textContent = `${h.label}: ${h.summary}`;
      });
      ui.hotspotBar.appendChild(btn);
    });

    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }

  async function mountScene(container, sceneSpec) {
    if (!container || !sceneSpec) return () => {};
    const ui = createSceneUI(container, sceneSpec);

    const THREE = hasWebGL() ? await loadThreeJS() : null;
    if (!THREE) {
      return mount2DFallback(ui, sceneSpec);
    }

    const width = ui.stage.clientWidth || 540;
    const height = ui.stage.clientHeight || 290;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x06111c);

    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    const defaultCam = { theta: 0.4, phi: 1.15, radius: 9.2, panX: 0, panY: 0 };
    const camState = { ...defaultCam };

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.domElement.className = "vision-3d-canvas";
    ui.stage.insertBefore(renderer.domElement, ui.labelOverlay);

    scene.add(new THREE.AmbientLight(0xffffff, 0.7));
    const dirLight = new THREE.DirectionalLight(0x9be7ff, 1.1);
    dirLight.position.set(5, 8, 6);
    scene.add(dirLight);

    const rootGroup = new THREE.Group();
    scene.add(rootGroup);

    const { labels, animators } = buildThreeScene(THREE, sceneSpec.id, rootGroup);

    const labelEls = labels.map((item) => {
      const el = document.createElement("span");
      el.className = "vision-3d-label-tag";
      el.textContent = item.text;
      ui.labelOverlay.appendChild(el);
      return { el, obj: item.obj, step: item.step };
    });

    let playing = !(window.VisionMotionPreference && window.VisionMotionPreference());
    let showLabels = true;
    let simTime = 0;
    let rafId = null;
    let disposed = false;
    let dragging = false;
    let dragMode = "rotate";
    let lastX = 0;
    let lastY = 0;

    ui.playBtn.textContent = playing ? "⏸ Pause" : "▶ Play";

    function updateCamera() {
      const x = camState.panX + camState.radius * Math.sin(camState.phi) * Math.sin(camState.theta);
      const y = camState.panY + camState.radius * Math.cos(camState.phi);
      const z = camState.radius * Math.sin(camState.phi) * Math.cos(camState.theta);
      camera.position.set(x, y, z);
      camera.lookAt(camState.panX, camState.panY, 0);
    }
    updateCamera();

    const dom = renderer.domElement;
    const onPointerDown = (e) => {
      dragging = true;
      dragMode = e.button === 2 || e.shiftKey ? "pan" : "rotate";
      lastX = e.clientX;
      lastY = e.clientY;
    };
    const onPointerMove = (e) => {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      if (dragMode === "pan") {
        camState.panX -= dx * 0.012;
        camState.panY += dy * 0.012;
      } else {
        camState.theta -= dx * 0.01;
        camState.phi = Math.max(0.2, Math.min(Math.PI - 0.2, camState.phi - dy * 0.01));
      }
      updateCamera();
    };
    const onPointerUp = () => { dragging = false; };
    const onWheel = (e) => {
      e.preventDefault();
      camState.radius = Math.max(3.2, Math.min(18, camState.radius + e.deltaY * 0.008));
      updateCamera();
    };
    const onContextMenu = (e) => e.preventDefault();

    dom.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    dom.addEventListener("wheel", onWheel, { passive: false });
    dom.addEventListener("contextmenu", onContextMenu);

    ui.playBtn.addEventListener("click", () => {
      playing = !playing;
      ui.playBtn.textContent = playing ? "⏸ Pause" : "▶ Play";
    });
    ui.labelsBtn.addEventListener("click", () => {
      showLabels = !showLabels;
      ui.labelsBtn.classList.toggle("active", showLabels);
      ui.labelOverlay.style.display = showLabels ? "block" : "none";
    });
    ui.resetBtn.addEventListener("click", () => {
      Object.assign(camState, defaultCam);
      updateCamera();
    });

    ui.hotspots.forEach((h, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vision-3d-hotspot-btn";
      btn.textContent = `${h.step || idx + 1}. ${h.label}`;
      btn.addEventListener("click", () => {
        ui.hotspotBar.querySelectorAll("button").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        ui.explanationBox.textContent = `${h.label}: ${h.summary}`;
        labelEls.forEach(item => item.el.classList.toggle("highlighted", item.step === (h.step || idx + 1)));
      });
      ui.hotspotBar.appendChild(btn);
    });

    const onResize = () => {
      if (disposed) return;
      const w = ui.stage.clientWidth || 540;
      const h = ui.stage.clientHeight || 290;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", onResize);

    const tempVec = new THREE.Vector3();
    function animate() {
      if (disposed) return;
      if (playing) {
        simTime += 0.016;
        animators.forEach(fn => fn(simTime));
      }
      renderer.render(scene, camera);

      if (showLabels) {
        const w = ui.stage.clientWidth || width;
        const h = ui.stage.clientHeight || height;
        labelEls.forEach(({ el, obj }) => {
          obj.getWorldPosition(tempVec);
          tempVec.project(camera);
          const visible = tempVec.z < 1 && tempVec.z > -1;
          el.style.display = visible ? "inline-block" : "none";
          if (visible) {
            el.style.left = `${(tempVec.x * 0.5 + 0.5) * w}px`;
            el.style.top = `${(-tempVec.y * 0.5 + 0.5) * h}px`;
          }
        });
      }
      rafId = requestAnimationFrame(animate);
    }
    rafId = requestAnimationFrame(animate);

    return function dispose() {
      disposed = true;
      if (rafId) cancelAnimationFrame(rafId);
      dom.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      dom.removeEventListener("wheel", onWheel);
      dom.removeEventListener("contextmenu", onContextMenu);
      window.removeEventListener("resize", onResize);
      scene.traverse((obj) => {
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) {
          if (Array.isArray(obj.material)) obj.material.forEach(m => m.dispose());
          else obj.material.dispose();
        }
      });
      renderer.dispose();
    };
  }

  window.Vision3DEngine = {
    mountScene,
    hasWebGL,
  };
})();
