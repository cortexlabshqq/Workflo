import { createRequire } from "node:module";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { execFile } from "node:child_process";
import { promisify } from "node:util";

// Resolve the dependency of the package whose global setup started us, rather
// than introducing a new root dependency or borrowing another worktree's code.
const require = createRequire(path.resolve("package.json"));
const embeddedEntry = require.resolve("embedded-postgres");
const { default: EmbeddedPostgres } = await import(
  pathToFileURL(embeddedEntry).href
);
const windowsPgCtl = process.platform === "win32"
  ? (await import(pathToFileURL(createRequire(embeddedEntry).resolve("@embedded-postgres/windows-x64")).href)).pg_ctl
  : undefined;
const execute = promisify(execFile);
const [port, database, prefix] = process.argv.slice(2);
const directory = await mkdtemp(path.join(tmpdir(), prefix));
let diagnostic = "";
const embedded = new EmbeddedPostgres({
  databaseDir: directory,
  port: Number(port),
  user: "postgres",
  password: "postgres",
  persistent: false,
  initdbFlags: ["--encoding=UTF-8", "--locale=C"],
  onLog: message => {
    diagnostic = (diagnostic + String(message)).slice(-8192);
  },
  onError: error => process.stderr.write(String(error) + "\n"),
});

let cleanup;
async function windowsControl(args) {
  return execute(windowsPgCtl, ["-D", directory, ...args], {
    windowsHide: true,
    timeout: 40_000,
    env: { ...process.env, LC_MESSAGES: "C" },
  });
}
function stop() {
  return (cleanup ??= (async () => {
    // A failed server start can leave the pinned library's process reference
    // pointing at an already exited child; its stop() would wait forever.
    const server = embedded.process;
    if (server && (server.exitCode !== null || server.signalCode !== null)) {
      embedded.process = undefined;
    }
    if (windowsPgCtl) {
      let running = true;
      try {
        await windowsControl(["status"]);
      } catch (error) {
        // pg_ctl status documents exit 3 as no running server.
        if (error.code !== 3) throw error;
        running = false;
      }
      if (running) await windowsControl(["-m", "immediate", "-w", "-t", "30", "stop"]);
    } else {
      await embedded.stop();
    }
    await rm(directory, { recursive: true, force: true });
  })());
}
function report(error) {
  if (process.connected)
    process.send({ type: "error", message: `${String(error)}\n${diagnostic}` });
  process.exitCode = 1;
}
async function shutdown() {
  try {
    await startup.catch(() => undefined);
    await stop();
  } catch (error) {
    report(error);
  } finally {
    if (process.connected) process.disconnect();
  }
}
process.on("message", message => {
  if (message?.type === "stop") void shutdown();
});
process.once("disconnect", () => {
  void shutdown();
});
const startup = (async () => {
  await embedded.initialise();
  if (windowsPgCtl) {
    // pg_ctl creates a restricted Windows token. Direct postgres.exe refuses
    // GitHub's administrator account; never weaken that server safety check.
    try {
      await windowsControl(["-w", "-t", "30", "-l", path.join(directory, "server.log"), "-o", `-p ${Number(port)} -h 127.0.0.1`, "start"]);
    } catch (error) {
      diagnostic += await readFile(path.join(directory, "server.log"), "utf8").catch(() => "");
      diagnostic = diagnostic.slice(-8192);
      throw error;
    }
  } else {
    await embedded.start();
  }
  const client = embedded.getPgClient("postgres", "127.0.0.1");
  try {
    await client.connect();
    await client.query(`CREATE DATABASE ${client.escapeIdentifier(database)}`);
  } finally {
    await client.end();
  }
  const pid = Number(
    (await readFile(path.join(directory, "postmaster.pid"), "utf8")).split(
      "\n"
    )[0]
  );
  if (process.connected) process.send({ type: "ready", pid, directory });
})();
startup.catch(async error => {
  report(error ?? new Error("PostgreSQL failed to start"));
  try {
    await stop();
  } catch (cleanupError) {
    report(cleanupError);
  }
  if (process.connected) process.disconnect();
});
