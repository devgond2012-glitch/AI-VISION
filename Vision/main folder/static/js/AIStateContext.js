(function () {
  const states = new Set([
    "idle",
    "listening",
    "thinking",
    "speaking",
    "searching",
    "error",
    "protection"
  ]);
  const listeners = new Set();
  let current = { name: "idle", label: "Ready when you are", level: 0, protected: false };

  function set(name, label, level) {
    if (!states.has(name)) throw new TypeError(`Unsupported Vision state: ${name}`);
    current = {
      ...current,
      name,
      label: String(label || ""),
      level: name === "listening" || name === "speaking"
        ? Math.max(0, Math.min(1, Number(level) || 0))
        : 0
    };
    if (name === "protection") current.protected = true;
    if (name !== "protection" && name !== "error") current.protected = false;
    listeners.forEach(listener => listener({ ...current }));
  }

  function setLevel(level) {
    current = { ...current, level: Math.max(0, Math.min(1, Number(level) || 0)) };
    listeners.forEach(listener => listener({ ...current }));
  }

  function setProtection(active, label) {
    current = {
      ...current,
      name: active ? "protection" : "idle",
      label: String(label || (active ? "Protection active" : "Ready when you are")),
      protected: Boolean(active),
      level: 0
    };
    listeners.forEach(listener => listener({ ...current }));
  }

  window.AIStateContext = {
    getState: () => ({ ...current }),
    set,
    setLevel,
    setProtection,
    subscribe(listener) {
      listeners.add(listener);
      listener({ ...current });
      return () => listeners.delete(listener);
    }
  };
})();
