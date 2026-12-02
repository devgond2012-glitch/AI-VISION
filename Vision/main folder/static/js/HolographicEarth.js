(function () {
  const vertexSource = `
    attribute vec3 a_position;
    attribute vec2 a_uv;
    uniform mat4 u_projection;
    uniform float u_rotation;
    uniform float u_scene_scale;
    varying vec2 v_uv;
    varying vec3 v_normal;
    void main() {
      float c = cos(u_rotation);
      float s = sin(u_rotation);
      vec3 globePosition = a_position * (0.74 * u_scene_scale);
      vec3 rotated = vec3(c * globePosition.x + s * globePosition.z, globePosition.y,
                          -s * globePosition.x + c * globePosition.z);
      v_uv = a_uv;
      v_normal = normalize(rotated);
      gl_Position = u_projection * vec4(rotated.x, rotated.y, rotated.z - 3.35, 1.0);
    }
  `;
  const fragmentSource = `
    precision mediump float;
    uniform sampler2D u_map;
    uniform float u_level;
    uniform float u_time;
    uniform float u_state;
    varying vec2 v_uv;
    varying vec3 v_normal;
    void main() {
      vec3 normal = normalize(v_normal);
      vec3 light = normalize(vec3(-0.45, 0.38, 0.82));
      float diffuse = max(dot(normal, light), 0.0);
      vec3 viewDirection = vec3(0.0, 0.0, 1.0);
      float rim = pow(1.0 - max(dot(normal, viewDirection), 0.0), 2.3);
      vec3 ocean = texture2D(u_map, v_uv).rgb;
      float grid = max(
        1.0 - smoothstep(0.0, 0.014, abs(fract(v_uv.x * 36.0) - 0.5)),
        1.0 - smoothstep(0.0, 0.014, abs(fract(v_uv.y * 18.0) - 0.5))
      );
      float scanning = 0.0;
      if ((u_state > 1.5 && u_state < 2.5) || (u_state > 3.5 && u_state < 4.5)) {
        float scan = fract(v_uv.y - u_time * 0.32);
        scanning = (1.0 - smoothstep(0.0, 0.025, min(scan, 1.0 - scan))) * 0.46;
      }
      float energy = 0.08 + u_level * 0.24;
      vec3 color = ocean * (0.34 + diffuse * 0.9);
      color += vec3(0.015, 0.4, 0.72) * rim * (0.7 + energy);
      color += vec3(0.04, 0.48, 0.72) * grid * (0.22 + u_level * 0.12);
      color += vec3(0.04, 0.62, 0.86) * scanning;
      if (u_state > 5.5 && u_state < 6.5) color += vec3(0.45, 0.08, 0.06) * rim * 0.45;
      if (u_state > 6.5) color += vec3(0.02, 0.7, 0.5) * rim * 0.7;
      gl_FragColor = vec4(color, 0.96);
    }
  `;
  const orbitVertexSource = `
    attribute vec3 a_position;
    uniform mat4 u_projection;
    uniform float u_scene_scale;
    uniform float u_globe_rotation;
    uniform float u_orbit_rotation;
    uniform float u_tilt_x;
    uniform float u_tilt_z;
    uniform float u_radius;
    uniform float u_particle;
    uniform float u_particle_angle;
    varying float v_point;
    void main() {
      float angle = u_particle > 0.5
        ? u_particle_angle
        : atan(a_position.z, a_position.x);
      vec3 position = vec3(cos(angle) * u_radius, 0.0, sin(angle) * u_radius)
        * u_scene_scale;
      float cx = cos(u_tilt_x);
      float sx = sin(u_tilt_x);
      position = vec3(position.x, position.y * cx - position.z * sx,
                       position.y * sx + position.z * cx);
      float cz = cos(u_tilt_z);
      float sz = sin(u_tilt_z);
      position = vec3(position.x * cz - position.y * sz,
                       position.x * sz + position.y * cz, position.z);
      float co = cos(u_orbit_rotation);
      float so = sin(u_orbit_rotation);
      position = vec3(co * position.x + so * position.z, position.y,
                       -so * position.x + co * position.z);
      float cg = cos(u_globe_rotation);
      float sg = sin(u_globe_rotation);
      position = vec3(cg * position.x + sg * position.z, position.y,
                       -sg * position.x + cg * position.z);
      v_point = u_particle;
      gl_PointSize = 4.0;
      gl_Position = u_projection * vec4(position.x, position.y, position.z - 3.35, 1.0);
    }
  `;
  const orbitFragmentSource = `
    precision mediump float;
    uniform vec4 u_color;
    uniform float u_state;
    uniform float u_level;
    varying float v_point;
    void main() {
      vec3 color = u_color.rgb;
      float alpha = u_color.a;
      if (u_state > 0.5 && u_state < 1.5) {
        color = mix(color, vec3(0.14, 0.83, 1.0), 0.18 + u_level * 0.22);
        alpha *= 1.0 + u_level * 0.32;
      } else if (u_state > 1.5 && u_state < 4.5) {
        color = mix(color, vec3(0.2, 0.72, 1.0), 0.18);
      } else if (u_state > 5.5 && u_state < 6.5) {
        color = mix(color, vec3(1.0, 0.25, 0.28), 0.42);
      } else if (u_state > 6.5) {
        color = mix(color, vec3(0.1, 0.85, 0.7), 0.24);
      }
      if (v_point > 0.5) {
        color = mix(color, vec3(0.62, 0.94, 1.0), 0.42 + u_level * 0.28);
        alpha = min(1.0, alpha * (1.2 + u_level * 0.65));
        float distanceFromCenter = distance(gl_PointCoord, vec2(0.5));
        alpha *= 1.0 - smoothstep(0.16, 0.5, distanceFromCenter);
      }
      gl_FragColor = vec4(color, alpha);
    }
  `;
  const stateIds = {
    idle: 0,
    listening: 1,
    thinking: 2,
    speaking: 3,
    searching: 4,
    error: 6,
    protection: 7
  };
  const orbitalRings = [
    { radius: 0.9, tiltX: 0.08, tiltZ: 0.04, speed: 0.075, phase: 0, color: [0.12, 0.72, 0.9, 0.68], particle: true },
    { radius: 1.08, tiltX: 0.72, tiltZ: 0.2, speed: -0.12, phase: 1.1, color: [0.18, 0.48, 0.82, 0.54], particle: true },
    { radius: 1.2, tiltX: -0.58, tiltZ: -0.28, speed: 0.095, phase: 2.2, color: [0.19, 0.42, 0.75, 0.44], particle: true }
  ];
  const sceneScale = 0.78;
  const landmasses = [
    [[-168, 70], [-145, 70], [-128, 57], [-124, 48], [-117, 33], [-105, 25], [-98, 18], [-83, 9], [-78, 25], [-66, 45], [-55, 52], [-80, 60], [-104, 73], [-140, 73]],
    [[-81, 12], [-68, 10], [-52, -2], [-44, -15], [-53, -34], [-70, -55], [-76, -30], [-80, -5]],
    [[-12, 72], [30, 71], [56, 61], [83, 58], [119, 53], [145, 47], [160, 59], [178, 52], [158, 37], [142, 30], [132, 8], [112, -7], [103, 7], [91, 22], [73, 8], [58, 24], [44, 13], [32, 30], [18, 37], [0, 50], [-10, 59]],
    [[-17, 36], [8, 37], [33, 30], [42, 12], [34, -12], [19, -35], [5, -34], [-9, -17], [-17, 5]],
    [[112, -11], [132, -10], [151, -24], [145, -39], [126, -43], [114, -33]],
    [[-49, 82], [-23, 78], [-28, 61], [-43, 58], [-55, 70]],
    [[-180, -68], [-120, -73], [-55, -69], [5, -75], [65, -69], [125, -74], [180, -68], [180, -89], [-180, -89]]
  ];

  function compile(gl, type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const error = gl.getShaderInfoLog(shader);
      gl.deleteShader(shader);
      throw new Error(error || "Holographic Earth shader compilation failed.");
    }
    return shader;
  }

  function createProgram(gl, vertexSource, fragmentSource) {
    const vertexShader = compile(gl, gl.VERTEX_SHADER, vertexSource);
    const fragmentShader = compile(gl, gl.FRAGMENT_SHADER, fragmentSource);
    const program = gl.createProgram();
    gl.attachShader(program, vertexShader);
    gl.attachShader(program, fragmentShader);
    gl.linkProgram(program);
    gl.deleteShader(vertexShader);
    gl.deleteShader(fragmentShader);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      const error = gl.getProgramInfoLog(program);
      gl.deleteProgram(program);
      throw new Error(error || "Holographic Earth shader linking failed.");
    }
    return program;
  }

  function createOrbitBuffers(gl, segments = 360) {
    const vertices = new Float32Array((segments + 1) * 3);
    for (let index = 0; index <= segments; index++) {
      const angle = (index / segments) * Math.PI * 2;
      vertices[index * 3] = Math.cos(angle);
      vertices[index * 3 + 2] = Math.sin(angle);
    }
    const ringBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, ringBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
    const particleBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, particleBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([1, 0, 0]), gl.STATIC_DRAW);
    return { ringBuffer, particleBuffer, vertexCount: segments + 1 };
  }

  function createMapTexture(gl) {
    const map = document.createElement("canvas");
    map.width = 1024;
    map.height = 512;
    const context = map.getContext("2d");
    const ocean = context.createLinearGradient(0, 0, 0, map.height);
    ocean.addColorStop(0, "#07274f");
    ocean.addColorStop(0.52, "#03182f");
    ocean.addColorStop(1, "#061d3b");
    context.fillStyle = ocean;
    context.fillRect(0, 0, map.width, map.height);
    landmasses.forEach(points => {
      const coordinates = points.map(([longitude, latitude]) => [
        ((longitude + 180) / 360) * map.width,
        ((90 - latitude) / 180) * map.height
      ]);
      const midpoint = (first, second) => [
        (first[0] + second[0]) / 2,
        (first[1] + second[1]) / 2
      ];
      context.beginPath();
      const firstPoint = midpoint(coordinates[coordinates.length - 1], coordinates[0]);
      context.moveTo(firstPoint[0], firstPoint[1]);
      coordinates.forEach((point, index) => {
        const nextPoint = coordinates[(index + 1) % coordinates.length];
        const nextMidpoint = midpoint(point, nextPoint);
        context.quadraticCurveTo(point[0], point[1], nextMidpoint[0], nextMidpoint[1]);
      });
      context.closePath();
      context.fillStyle = "#21b6d2";
      context.shadowColor = "#1adfff";
      context.shadowBlur = 12;
      context.fill();
      context.shadowBlur = 0;
      context.strokeStyle = "rgba(139, 247, 255, .76)";
      context.lineWidth = 2;
      context.stroke();
    });
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, map);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return texture;
  }

  function createSphere(gl, latitudeSegments, longitudeSegments) {
    const vertices = [];
    const uvs = [];
    const indices = [];
    for (let latitude = 0; latitude <= latitudeSegments; latitude++) {
      const v = latitude / latitudeSegments;
      const theta = v * Math.PI;
      for (let longitude = 0; longitude <= longitudeSegments; longitude++) {
        const u = longitude / longitudeSegments;
        const phi = u * Math.PI * 2;
        vertices.push(
          Math.sin(theta) * Math.cos(phi),
          Math.cos(theta),
          Math.sin(theta) * Math.sin(phi)
        );
        uvs.push(u, 1 - v);
      }
    }
    for (let latitude = 0; latitude < latitudeSegments; latitude++) {
      for (let longitude = 0; longitude < longitudeSegments; longitude++) {
        const first = latitude * (longitudeSegments + 1) + longitude;
        const next = first + longitudeSegments + 1;
        indices.push(first, next + 1, next, first, first + 1, next + 1);
      }
    }

    const positionBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, positionBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.STATIC_DRAW);
    const uvBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, uvBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(uvs), gl.STATIC_DRAW);
    const indexBuffer = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW);
    return { positionBuffer, uvBuffer, indexBuffer, indexCount: indices.length };
  }

  function projectionMatrix(aspect, fieldOfView, near, far) {
    const focalLength = 1 / Math.tan(fieldOfView / 2);
    const range = 1 / (near - far);
    return new Float32Array([
      focalLength / aspect, 0, 0, 0,
      0, focalLength, 0, 0,
      0, 0, (near + far) * range, -1,
      0, 0, 2 * near * far * range, 0
    ]);
  }

  function mount(root) {
    const canvas = root.querySelector(".earth-canvas");
    const fallback = root.querySelector(".earth-fallback");
    if (!canvas) return () => {};
    let gl = null;
    let animationFrame = null;
    let disposed = false;
    let visible = true;
    let state = { name: "idle", level: 0 };
    let program = null;
    let orbitProgram = null;
    let sphere = null;
    let orbitBuffers = null;
    let texture = null;
    let pointerX = 0;
    let pointerY = 0;
    let currentX = 0;
    let currentY = 0;
    let visualLevel = 0;
    let orbitSpeed = 1;
    let rotationSpeed = 0.12;
    const orbitalAngles = orbitalRings.map(ring => ring.phase);
    let startedAt = performance.now();
    let previousFrame = startedAt;
    let rotation = 0;
    let unsubscribe = () => {};
    let reduceMotion = window.VisionMotionPreference
      ? window.VisionMotionPreference()
      : window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    try {
      gl = canvas.getContext("webgl", {
        alpha: true,
        antialias: true,
        powerPreference: "low-power",
        preserveDrawingBuffer: false
      });
      if (!gl) throw new Error("WebGL is unavailable.");
      program = createProgram(gl, vertexSource, fragmentSource);
      orbitProgram = createProgram(gl, orbitVertexSource, orbitFragmentSource);
      sphere = createSphere(gl, 48, 64);
      orbitBuffers = createOrbitBuffers(gl);
      texture = createMapTexture(gl);
      gl.useProgram(program);
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindBuffer(gl.ARRAY_BUFFER, sphere.positionBuffer);
      const positionLocation = gl.getAttribLocation(program, "a_position");
      gl.enableVertexAttribArray(positionLocation);
      gl.vertexAttribPointer(positionLocation, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, sphere.uvBuffer);
      const uvLocation = gl.getAttribLocation(program, "a_uv");
      gl.enableVertexAttribArray(uvLocation);
      gl.vertexAttribPointer(uvLocation, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, sphere.indexBuffer);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.uniform1i(gl.getUniformLocation(program, "u_map"), 0);
      gl.clearColor(0, 0, 0, 0);
      canvas.classList.add("webgl-ready");
      if (fallback) fallback.hidden = true;
    } catch (error) {
      if (gl) {
        if (sphere) {
          gl.deleteBuffer(sphere.positionBuffer);
          gl.deleteBuffer(sphere.uvBuffer);
          gl.deleteBuffer(sphere.indexBuffer);
          sphere = null;
        }
        if (orbitBuffers) {
          gl.deleteBuffer(orbitBuffers.ringBuffer);
          gl.deleteBuffer(orbitBuffers.particleBuffer);
          orbitBuffers = null;
        }
        if (texture) {
          gl.deleteTexture(texture);
          texture = null;
        }
        if (program) {
          gl.deleteProgram(program);
          program = null;
        }
        if (orbitProgram) {
          gl.deleteProgram(orbitProgram);
          orbitProgram = null;
        }
      }
      if (fallback) fallback.hidden = false;
      canvas.hidden = true;
      root.dataset.renderer = "fallback";
      console.warn("Holographic Earth is using its image fallback:", error.message);
    }

    const uniforms = gl && program ? {
      projection: gl.getUniformLocation(program, "u_projection"),
      rotation: gl.getUniformLocation(program, "u_rotation"),
      sceneScale: gl.getUniformLocation(program, "u_scene_scale"),
      level: gl.getUniformLocation(program, "u_level"),
      time: gl.getUniformLocation(program, "u_time"),
      state: gl.getUniformLocation(program, "u_state")
    } : null;
    const orbitUniforms = gl && orbitProgram ? {
      projection: gl.getUniformLocation(orbitProgram, "u_projection"),
      sceneScale: gl.getUniformLocation(orbitProgram, "u_scene_scale"),
      globeRotation: gl.getUniformLocation(orbitProgram, "u_globe_rotation"),
      orbitRotation: gl.getUniformLocation(orbitProgram, "u_orbit_rotation"),
      tiltX: gl.getUniformLocation(orbitProgram, "u_tilt_x"),
      tiltZ: gl.getUniformLocation(orbitProgram, "u_tilt_z"),
      radius: gl.getUniformLocation(orbitProgram, "u_radius"),
      particle: gl.getUniformLocation(orbitProgram, "u_particle"),
      particleAngle: gl.getUniformLocation(orbitProgram, "u_particle_angle"),
      color: gl.getUniformLocation(orbitProgram, "u_color"),
      state: gl.getUniformLocation(orbitProgram, "u_state"),
      level: gl.getUniformLocation(orbitProgram, "u_level")
    } : null;

    function resize() {
      if (!gl || !uniforms || disposed) return;
      const bounds = canvas.getBoundingClientRect();
      const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
      const width = Math.max(1, Math.round(bounds.width * ratio));
      const height = Math.max(1, Math.round(bounds.height * ratio));
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      gl.viewport(0, 0, width, height);
      gl.useProgram(program);
      gl.uniform1f(uniforms.sceneScale, sceneScale);
      gl.uniformMatrix4fv(
        uniforms.projection,
        false,
        projectionMatrix(width / height, Math.PI / 3.2, 0.1, 100)
      );
      if (orbitUniforms) {
        gl.useProgram(orbitProgram);
        gl.uniform1f(orbitUniforms.sceneScale, sceneScale);
        gl.uniformMatrix4fv(
          orbitUniforms.projection,
          false,
          projectionMatrix(width / height, Math.PI / 3.2, 0.1, 100)
        );
      }
    }

    function drawOrbitalSystem(delta, globeRotation) {
      if (!orbitUniforms || !orbitBuffers) return;
      gl.useProgram(orbitProgram);
      gl.uniform1f(orbitUniforms.globeRotation, globeRotation);
      gl.uniform1f(orbitUniforms.state, stateIds[state.name] || 0);
      gl.uniform1f(orbitUniforms.level, visualLevel);
      const positionLocation = gl.getAttribLocation(orbitProgram, "a_position");
      gl.enableVertexAttribArray(positionLocation);
      // vertexAttribPointer captures the currently bound ARRAY_BUFFER.
      gl.bindBuffer(gl.ARRAY_BUFFER, orbitBuffers.ringBuffer);
      gl.vertexAttribPointer(
        positionLocation,
        3,
        gl.FLOAT,
        false,
        0,
        0
      );
      gl.depthMask(false);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
      gl.lineWidth(1);
      gl.disable(gl.DEPTH_TEST);
      orbitalRings.forEach((ring, index) => {
        if (!reduceMotion) {
          orbitalAngles[index] = (
            orbitalAngles[index] + delta * ring.speed * orbitSpeed + Math.PI * 2
          ) % (Math.PI * 2);
        }
        const orbitRotation = orbitalAngles[index];
        gl.bindBuffer(gl.ARRAY_BUFFER, orbitBuffers.ringBuffer);
        gl.vertexAttribPointer(positionLocation, 3, gl.FLOAT, false, 0, 0);
        gl.uniform1f(orbitUniforms.particle, 0);
        gl.uniform1f(orbitUniforms.orbitRotation, orbitRotation);
        gl.uniform1f(orbitUniforms.tiltX, ring.tiltX);
        gl.uniform1f(orbitUniforms.tiltZ, ring.tiltZ);
        gl.uniform1f(orbitUniforms.radius, ring.radius);
        gl.uniform4f(
          orbitUniforms.color,
          ring.color[0],
          ring.color[1],
          ring.color[2],
          ring.color[3] * 0.16
        );
        gl.drawArrays(gl.LINE_LOOP, 0, orbitBuffers.vertexCount);
      });
      gl.enable(gl.DEPTH_TEST);
      orbitalRings.forEach((ring, index) => {
        const orbitRotation = orbitalAngles[index];
        gl.bindBuffer(gl.ARRAY_BUFFER, orbitBuffers.ringBuffer);
        gl.vertexAttribPointer(positionLocation, 3, gl.FLOAT, false, 0, 0);
        gl.uniform1f(orbitUniforms.particle, 0);
        gl.uniform1f(orbitUniforms.orbitRotation, orbitRotation);
        gl.uniform1f(orbitUniforms.tiltX, ring.tiltX);
        gl.uniform1f(orbitUniforms.tiltZ, ring.tiltZ);
        gl.uniform1f(orbitUniforms.radius, ring.radius);
        gl.uniform4fv(orbitUniforms.color, ring.color);
        gl.drawArrays(gl.LINE_LOOP, 0, orbitBuffers.vertexCount);
        if (ring.particle) {
          gl.bindBuffer(gl.ARRAY_BUFFER, orbitBuffers.particleBuffer);
          gl.vertexAttribPointer(positionLocation, 3, gl.FLOAT, false, 0, 0);
          gl.uniform1f(orbitUniforms.particle, 1);
          gl.uniform1f(orbitUniforms.particleAngle, orbitRotation * 2.4 + ring.phase);
          gl.drawArrays(gl.POINTS, 0, 1);
        }
      });
      gl.depthMask(true);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    }

    function draw(timestamp) {
      animationFrame = null;
      if (!gl || !uniforms || disposed || !visible || document.hidden) return;
      const delta = Math.min((timestamp - previousFrame) / 1000, 0.05);
      previousFrame = timestamp;
      const activeState = state.name === "listening" || state.name === "speaking";
      const targetLevel = activeState ? state.level || 0 : 0;
      const levelRate = targetLevel > visualLevel ? 13 : 4;
      visualLevel += (targetLevel - visualLevel) * (1 - Math.exp(-delta * levelRate));
      const targetOrbitSpeed = state.name === "listening" ? 1.55
        : state.name === "thinking" || state.name === "searching" ? 1.3
          : state.name === "speaking" ? 1.2 : 1;
      orbitSpeed += (targetOrbitSpeed - orbitSpeed) * (1 - Math.exp(-delta * 3.5));
      const targetRotationSpeed = state.name === "listening" ? 0.48
        : state.name === "thinking" || state.name === "searching" ? 0.4
          : state.name === "speaking" ? 0.34 : 0.12;
      rotationSpeed += (targetRotationSpeed - rotationSpeed) * (1 - Math.exp(-delta * 3.5));
      if (!reduceMotion) rotation += delta * rotationSpeed;
      currentX += (pointerX - currentX) * 0.035;
      currentY += (pointerY - currentY) * 0.035;
      root.style.setProperty("--earth-parallax-x", `${currentX * 5}px`);
      root.style.setProperty("--earth-parallax-y", `${currentY * 4}px`);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(program);
      const positionLocation = gl.getAttribLocation(program, "a_position");
      gl.bindBuffer(gl.ARRAY_BUFFER, sphere.positionBuffer);
      gl.enableVertexAttribArray(positionLocation);
      gl.vertexAttribPointer(positionLocation, 3, gl.FLOAT, false, 0, 0);
      const uvLocation = gl.getAttribLocation(program, "a_uv");
      gl.bindBuffer(gl.ARRAY_BUFFER, sphere.uvBuffer);
      gl.enableVertexAttribArray(uvLocation);
      gl.vertexAttribPointer(uvLocation, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, sphere.indexBuffer);
      gl.uniform1f(uniforms.rotation, rotation + currentX * 0.08);
      gl.uniform1f(uniforms.time, (timestamp - startedAt) / 1000);
      gl.uniform1f(uniforms.state, stateIds[state.name] || 0);
      gl.uniform1f(uniforms.level, visualLevel);
      gl.drawElements(gl.TRIANGLES, sphere.indexCount, gl.UNSIGNED_SHORT, 0);
      drawOrbitalSystem(delta, rotation + currentX * 0.08);
      if (!reduceMotion) animationFrame = requestAnimationFrame(draw);
    }

    function start() {
      if (!gl || !uniforms || disposed || !visible || document.hidden || animationFrame || reduceMotion) return;
      previousFrame = performance.now();
      animationFrame = requestAnimationFrame(draw);
    }

    const observer = new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      if (!visible && animationFrame) {
        cancelAnimationFrame(animationFrame);
        animationFrame = null;
      } else if (visible) {
        resize();
        if (reduceMotion) draw(performance.now());
        else start();
      }
    });
    const sizeObserver = typeof ResizeObserver === "undefined"
      ? null
      : new ResizeObserver(resize);
    observer.observe(root);
    sizeObserver?.observe(root);
    const onVisibilityChange = () => {
      if (document.hidden && animationFrame) {
        cancelAnimationFrame(animationFrame);
        animationFrame = null;
      } else {
        previousFrame = performance.now();
        if (reduceMotion) draw(performance.now());
        else start();
      }
    };
    const onPointerMove = event => {
      const bounds = root.getBoundingClientRect();
      pointerX = ((event.clientX - bounds.left) / bounds.width - 0.5) * 2;
      pointerY = ((event.clientY - bounds.top) / bounds.height - 0.5) * 2;
    };
    const onMotionPreferenceChange = () => {
      reduceMotion = window.VisionMotionPreference
        ? window.VisionMotionPreference()
        : window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (animationFrame) {
        cancelAnimationFrame(animationFrame);
        animationFrame = null;
      }
      if (reduceMotion) draw(performance.now());
      else start();
    };
    const onContextLost = event => {
      event.preventDefault();
      if (fallback) fallback.hidden = false;
      canvas.hidden = true;
      root.dataset.renderer = "fallback";
      if (animationFrame) cancelAnimationFrame(animationFrame);
      animationFrame = null;
    };
    const onEarthClick = event => {
      if (
        root.dataset.listenToggle !== "true" ||
        !event.target.closest(".earth-canvas, .earth-fallback")
      ) return;
      const bounds = event.target.getBoundingClientRect();
      const offsetX = event.clientX - (bounds.left + bounds.width / 2);
      const offsetY = event.clientY - (bounds.top + bounds.height / 2);
      if (event.target.matches(".earth-canvas")) {
        const globeRadius = bounds.height * 0.5
          * (1 / Math.tan(Math.PI / 3.2 / 2)) * 0.74 * sceneScale / 3.35;
        if (offsetX * offsetX + offsetY * offsetY > globeRadius * globeRadius * 1.12) return;
      } else if (
        Math.abs(offsetX) > bounds.width * 0.23 ||
        Math.abs(offsetY) > bounds.height * 0.23
      ) {
        return;
      }
      if (window.VisionEarthToggleListening) window.VisionEarthToggleListening();
    };

    resize();
    unsubscribe = window.AIStateContext?.subscribe(nextState => {
      state = nextState;
      root.dataset.state = nextState.name;
      root.setAttribute("aria-label", `Holographic Earth: ${nextState.label}`);
      root.style.setProperty("--earth-audio-level", String(nextState.level || 0));
      root.querySelectorAll(".earth-state-label").forEach(label => {
        label.textContent = nextState.label;
      });
      if (nextState.name === "protection" && nextState.protected) root.classList.add("protected");
      else root.classList.remove("protected");
      if (reduceMotion) draw(performance.now());
      else if (!animationFrame) start();
    }) || (() => {});
    window.addEventListener("resize", resize, { passive: true });
    window.addEventListener("vision-motion-change", onMotionPreferenceChange);
    document.addEventListener("visibilitychange", onVisibilityChange);
    root.addEventListener("pointermove", onPointerMove, { passive: true });
    root.addEventListener("click", onEarthClick);
    canvas.addEventListener("webglcontextlost", onContextLost, false);
    if (gl) {
      if (reduceMotion) draw(performance.now());
      else start();
    }

    return () => {
      disposed = true;
      unsubscribe();
      observer.disconnect();
      sizeObserver?.disconnect();
      window.removeEventListener("resize", resize);
      window.removeEventListener("vision-motion-change", onMotionPreferenceChange);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      root.removeEventListener("pointermove", onPointerMove);
      root.removeEventListener("click", onEarthClick);
      canvas.removeEventListener("webglcontextlost", onContextLost);
      if (animationFrame) cancelAnimationFrame(animationFrame);
      if (gl) {
        if (sphere) {
          gl.deleteBuffer(sphere.positionBuffer);
          gl.deleteBuffer(sphere.uvBuffer);
          gl.deleteBuffer(sphere.indexBuffer);
        }
        if (texture) gl.deleteTexture(texture);
        if (program) gl.deleteProgram(program);
        if (orbitBuffers) {
          gl.deleteBuffer(orbitBuffers.ringBuffer);
          gl.deleteBuffer(orbitBuffers.particleBuffer);
        }
        if (orbitProgram) gl.deleteProgram(orbitProgram);
        const extension = gl.getExtension("WEBGL_lose_context");
        if (extension) extension.loseContext();
      }
    };
  }

  window.HolographicEarth = { mount };
})();
