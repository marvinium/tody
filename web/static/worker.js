importScripts("runner.js", "../engine/engine.js");

const OUTPUT_LIMIT = 200000;

const ready = (async () => {
  const [wasmModule, dataPackage] = await Promise.all([
    WebAssembly.compileStreaming(fetch("../engine/engine.wasm")),
    fetch("../engine/engine.data").then(r => {
      if (!r.ok) throw new Error(`engine.data: ${r.status}`);
      return r.arrayBuffer();
    }),
  ]);
  return todyRunner(createEngine, { wasmModule, dataPackage, locateFile: f => "../engine/" + f });
})();

ready.then(
  () => postMessage({ kind: "ready" }),
  e => postMessage({ kind: "fatal", text: String(e) }),
);

class OutputLimit extends Error {}

onmessage = async event => {
  const { id, type, source } = event.data;
  const runner = await ready;
  if (type === "format") {
    const r = await runner.format(source);
    postMessage({ id, kind: "formatted", code: r.code, text: r.code === 0 ? r.stdout : r.stderr });
    return;
  }
  let written = 0;
  const emit = kind => text => {
    written += text.length;
    if (written > OUTPUT_LIMIT) throw new OutputLimit();
    postMessage({ id, kind, text });
  };
  const started = performance.now();
  let result;
  try {
    result = await runner.run(source, emit("out"), emit("err"));
  } catch (e) {
    result = { phase: "run", code: 70, stopped: e instanceof OutputLimit ? "output" : String(e) };
  }
  postMessage({ id, kind: "done", ms: Math.round(performance.now() - started), ...result });
};
