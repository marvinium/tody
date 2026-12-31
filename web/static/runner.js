function todyRunner(createEngine, options) {
  const wasmModule = options.wasmModule;
  const dataPackage = options.dataPackage;

  function utf8Sink(emit) {
    const decoder = new TextDecoder();
    const bytes = [];
    return {
      put(b) {
        if (b === null) return;
        bytes.push(b);
        if (b === 10 || bytes.length >= 4096) this.flush();
      },
      flush() {
        if (bytes.length === 0) return;
        emit(decoder.decode(new Uint8Array(bytes.splice(0)), { stream: true }));
      },
    };
  }

  async function boot(onOut, onErr) {
    const out = utf8Sink(onOut);
    const err = utf8Sink(onErr);
    const config = {
      noInitialRun: true,
      preRun: [m => m.FS.init(() => null, b => out.put(b), b => err.put(b))],
      print: s => onOut(s + "\n"),
      printErr: s => onErr(s + "\n"),
    };
    if (options.locateFile) config.locateFile = options.locateFile;
    if (wasmModule) {
      config.instantiateWasm = (imports, done) => {
        WebAssembly.instantiate(wasmModule, imports).then(instance => done(instance, wasmModule));
        return {};
      };
    }
    if (dataPackage) config.getPreloadedPackage = () => dataPackage;
    const m = await createEngine(config);
    m.ccall("tody_boot", "number", [], []);
    return { m, out, err };
  }

  function start(engine, args) {
    const m = engine.m;
    const argv = m._malloc(4 * args.length);
    args.forEach((arg, i) => {
      const n = m.lengthBytesUTF8(arg) + 1;
      const p = m._malloc(n);
      m.stringToUTF8(arg, p, n);
      m.setValue(argv + 4 * i, p, "i32");
    });
    let code;
    try {
      code = m.ccall("tody_start", "number", ["number", "number"], [args.length, argv]);
    } catch (e) {
      if (!(e && e.name === "ExitStatus")) throw e;
      code = e.status;
    }
    engine.out.flush();
    engine.err.flush();
    return code;
  }

  function workIn(engine, files) {
    const fs = engine.m.FS;
    fs.mkdir("/work");
    for (const [name, text] of Object.entries(files)) {
      const parts = name.split("/");
      for (let i = 1; i < parts.length; i++) {
        const dir = "/work/" + parts.slice(0, i).join("/");
        if (!fs.analyzePath(dir).exists) fs.mkdir(dir);
      }
      fs.writeFile("/work/" + name, text);
    }
    fs.chdir("/work");
  }

  async function compiler(args, files) {
    let stdout = "";
    let stderr = "";
    const engine = await boot(s => { stdout += s; }, s => { stderr += s; });
    workIn(engine, files);
    const code = start(engine, ["tody"].concat(args));
    return { code, stdout, stderr };
  }

  async function run(source, onOut, onErr, name = "main.tody") {
    const built = await compiler(["emit", name], { [name]: source });
    if (built.code !== 0) return { phase: "compile", code: built.code, diagnostics: built.stderr };
    const engine = await boot(onOut, onErr);
    workIn(engine, { "main.ss": built.stdout });
    const code = start(engine, ["tody", "run", "main.ss"]);
    return { phase: "run", code, warnings: built.stderr };
  }

  async function format(source) {
    return compiler(["format", "main.tody"], { "main.tody": source });
  }

  async function signatures(source) {
    return compiler(["sig", "main.tody"], { "main.tody": source });
  }

  return { run, format, signatures, compiler };
}

if (typeof module !== "undefined") module.exports = todyRunner;
