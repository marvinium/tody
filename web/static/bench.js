(() => {
  const RUN_DELAY_MS = 400;
  const TIME_LIMIT_MS = 10000;
  const root = document.body.dataset.root;
  const bench = document.querySelector(".bench");
  if (!bench) return;

  const input = bench.querySelector(".code-input");
  const view = bench.querySelector(".code-view code");
  const out = bench.querySelector(".console-out");
  const status = bench.querySelector(".status");
  const runnable = bench.dataset.runnable === "yes";
  const original = input.value;

  function render() {
    view.innerHTML = todyHighlight(input.value) + "\n";
  }

  function setStatus(text, busy = false) {
    status.textContent = text;
    status.classList.toggle("busy", busy);
  }

  function append(text, cls) {
    if (!text) return;
    if (!cls) {
      out.append(text);
    } else {
      const span = document.createElement("span");
      span.className = cls;
      span.textContent = text;
      out.append(span);
    }
    out.scrollTop = out.scrollHeight;
  }

  function syncSize() {
    const pre = view.parentElement;
    input.style.width = pre.scrollWidth + "px";
    input.style.height = pre.scrollHeight + "px";
  }

  input.addEventListener("keydown", e => {
    if (input.readOnly) return;
    if (e.key === "Tab" && !e.shiftKey && !e.metaKey && !e.ctrlKey) {
      e.preventDefault();
      document.execCommand("insertText", false, "    ");
    } else if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      runNow();
    } else if (e.key === "Enter" && !e.shiftKey && !e.altKey) {
      const before = input.value.slice(0, input.selectionStart);
      const line = before.slice(before.lastIndexOf("\n") + 1);
      const indent = line.match(/^ */)[0] + (/[{(\[]\s*$/.test(line) ? "    " : "");
      e.preventDefault();
      document.execCommand("insertText", false, "\n" + indent);
    }
  });

  render();
  syncSize();
  if (!runnable) {
    input.readOnly = true;
    return;
  }

  let worker = null;
  let ready = false;
  let nextId = 0;
  let running = null;
  let pending = null;
  let timer = null;
  let watchdog = null;

  function startWorker() {
    ready = false;
    worker = new Worker(root + "static/worker.js");
    worker.onmessage = e => receive(e.data);
    worker.onerror = e => {
      setStatus("The compiler failed to load");
      append(String(e.message || e) + "\n", "err");
    };
  }

  function receive(msg) {
    if (msg.kind === "ready") {
      ready = true;
      setStatus("Ready");
      if (pending !== null) dispatch();
      return;
    }
    if (msg.kind === "fatal") {
      setStatus("The compiler failed to load");
      append(msg.text + "\n", "err");
      return;
    }
    if (!running || msg.id !== running.id) return;
    if (msg.kind === "out") append(msg.text);
    else if (msg.kind === "err") append(msg.text, "err");
    else if (msg.kind === "formatted") finishFormat(msg);
    else if (msg.kind === "done") finishRun(msg);
  }

  function dispatch() {
    if (!ready || running || pending === null) return;
    const job = pending;
    pending = null;
    running = { id: ++nextId, type: job.type };
    if (job.type === "run") {
      out.textContent = "";
      setStatus("Running", true);
    } else {
      setStatus("Formatting", true);
    }
    worker.postMessage({ id: running.id, type: job.type, source: job.source });
    watchdog = setTimeout(stopRunaway, TIME_LIMIT_MS);
  }

  function settle() {
    clearTimeout(watchdog);
    running = null;
    dispatch();
  }

  function finishRun(msg) {
    if (msg.phase === "compile") {
      append(msg.diagnostics, "err");
      setStatus("Did not compile");
    } else {
      if (msg.warnings) out.prepend(Object.assign(document.createElement("span"), { className: "warn", textContent: msg.warnings }));
      if (msg.stopped === "output") append("\n[stopped: too much output]\n", "exit");
      else if (msg.stopped) append(`\n[engine error: ${msg.stopped}]\n`, "err");
      else if (msg.code !== 0) append(`[exit code ${msg.code}]\n`, "exit");
      setStatus(`Ran in ${msg.ms} ms`);
    }
    settle();
  }

  function finishFormat(msg) {
    if (msg.code === 0) {
      input.value = msg.text.replace(/\n$/, "");
      render();
      syncSize();
      setStatus("Formatted");
    } else {
      out.textContent = "";
      append(msg.text, "err");
      setStatus("Could not format");
    }
    settle();
  }

  function stopRunaway() {
    worker.terminate();
    append(`\n[stopped after ${TIME_LIMIT_MS / 1000} s]\n`, "exit");
    running = null;
    setStatus("Stopped; reloading the compiler", true);
    startWorker();
  }

  function schedule(type) {
    pending = { type, source: input.value };
    dispatch();
  }

  function runNow() {
    clearTimeout(timer);
    schedule("run");
  }

  function changed() {
    render();
    syncSize();
    clearTimeout(timer);
    timer = setTimeout(runNow, RUN_DELAY_MS);
  }

  input.addEventListener("input", changed);
  bench.querySelector('[data-action="run"]').addEventListener("click", runNow);
  bench.querySelector('[data-action="format"]').addEventListener("click", () => schedule("format"));
  bench.querySelector('[data-action="reset"]').addEventListener("click", () => {
    input.value = original;
    changed();
  });

  startWorker();
})();
