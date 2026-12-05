import type { SandboxRunner, SpawnHandle } from "@workflo/sandbox";

function assertPid(pid: number): void {
  if (!Number.isSafeInteger(pid) || pid <= 0) throw new Error("Invalid process ID");
}

/**
 * killTree — platform-aware process-tree kill.
 *   linux: kill the process group (children share pgid)
 *   win32: taskkill /T on the parent includes (non-detached) children
 *
 * This is host-runner cleanup for development/tests, not production isolation
 * or Firecracker/KVM teardown evidence.
 */
export async function killTree(runner: SandboxRunner, pid: number): Promise<void> {
  assertPid(pid);
  if (process.platform === "win32") {
    await runner.exec("taskkill", ["/PID", String(pid), "/T", "/F"]).catch(() => undefined);
    return;
  }
  await runner.exec("sh", ["-c", `kill -KILL -${pid} 2>/dev/null || kill -KILL ${pid} 2>/dev/null || true`]).catch(
    () => undefined,
  );
}

export interface ProcEntry {
  pid: number;
  ppid: number;
}

/**
 * listProcesses — snapshot of (pid, ppid) on the host.
 *
 * Snapshot before signalling parents, including on Windows: taskkill cannot
 * discover children once their parent exits. An unavailable snapshot must fail
 * rather than allow verification to silently omit descendants.
 */
export async function listProcesses(runner: SandboxRunner): Promise<ProcEntry[]> {
  if (process.platform === "win32") {
    const res = await runner.exec("powershell.exe", [
      "-NoProfile", "-NonInteractive", "-Command",
      "Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress",
    ]);
    if (res.code !== 0) throw new Error("Windows process snapshot failed");
    const decoded: unknown = JSON.parse(res.stdout);
    const rows: unknown[] = Array.isArray(decoded) ? decoded : [decoded];
    return rows.flatMap((row) => {
      if (!row || typeof row !== "object") throw new Error("Invalid process snapshot");
      const { ProcessId: pid, ParentProcessId: ppid } = row as Record<string, unknown>;
      if (typeof pid !== "number" || typeof ppid !== "number" ||
          !Number.isSafeInteger(pid) || !Number.isSafeInteger(ppid) || pid < 0 || ppid < 0) {
        throw new Error("Invalid process snapshot");
      }
      return pid === 0 ? [] : [{ pid, ppid }];
    });
  }
  const res = await runner
    .exec("ps", ["-A", "-o", "pid=", "-o", "ppid="])
    .catch(() => ({ code: 1, stdout: "", stderr: "" }));
  if (res.code !== 0) throw new Error("Process snapshot failed");
  const entries: ProcEntry[] = [];
  for (const line of res.stdout.split("\n")) {
    if (!line.trim()) continue;
    const fields = line.trim().split(/\s+/);
    const pid = Number(fields[0]);
    const ppid = Number(fields[1]);
    if (fields.length === 2 && Number.isSafeInteger(pid) && Number.isSafeInteger(ppid) && pid > 0 && ppid >= 0) {
      entries.push({ pid, ppid });
    } else {
      throw new Error("Invalid process snapshot");
    }
  }
  return entries;
}

/**
 * collectDescendants — transitive children of `roots`.
 *
 * A child that detaches (setsid / detached spawn) leaves its parent's process
 * group, so a group kill misses it; and once its parent exits it is
 * reparented to init, so it can no longer be found by walking ppid. Callers
 * must snapshot the tree BEFORE signalling anything.
 */
export async function collectDescendants(
  runner: SandboxRunner,
  roots: number[],
): Promise<number[]> {
  roots.forEach(assertPid);
  const procs = await listProcesses(runner);
  if (procs.length === 0) return [];

  const childrenOf = new Map<number, number[]>();
  for (const { pid, ppid } of procs) {
    const siblings = childrenOf.get(ppid);
    if (siblings) siblings.push(pid);
    else childrenOf.set(ppid, [pid]);
  }

  const seen = new Set<number>(roots);
  const descendants: number[] = [];
  const queue = [...roots];
  while (queue.length > 0) {
    const pid = queue.shift() as number;
    for (const child of childrenOf.get(pid) ?? []) {
      if (seen.has(child)) continue;
      seen.add(child);
      descendants.push(child);
      queue.push(child);
    }
  }
  return descendants;
}

/** Kill a single pid (no process-group semantics). */
export async function killPid(runner: SandboxRunner, pid: number): Promise<void> {
  assertPid(pid);
  if (process.platform === "win32") return killTree(runner, pid);
  await runner
    .exec("sh", ["-c", `kill -KILL ${pid} 2>/dev/null || true`])
    .catch(() => undefined);
}

/** Whether a pid is still alive (platform-aware). */
export async function pidAlive(runner: SandboxRunner, pid: number): Promise<boolean> {
  assertPid(pid);
  if (process.platform === "win32") {
    const res = await runner
      .exec("tasklist", ["/FI", `PID eq ${pid}`, "/NH"])
      .catch(() => ({ code: 1, stdout: "", stderr: "" }));
    if (res.code !== 0) throw new Error("Windows process probe failed");
    return res.stdout.includes(String(pid));
  }
  // ESRCH confirms absence; EPERM and other probe errors are inconclusive.
  const res = await runner.exec("node", ["-e", [
    "try { process.kill(Number(process.argv[1]), 0); process.stdout.write('alive'); }",
    "catch (error) { if (error.code === 'ESRCH') process.stdout.write('dead');",
    "else { process.stderr.write('process probe failed'); process.exitCode = 1; } }",
  ].join(" "), String(pid)]);
  const state = res.stdout.trim();
  if (res.code !== 0 || (state !== "alive" && state !== "dead")) {
    throw new Error("Process probe failed");
  }
  return state === "alive";
}

export type { SandboxRunner, SpawnHandle };
