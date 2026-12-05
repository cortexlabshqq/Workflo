import { describe, expect, it, vi } from "vitest";
import type { SandboxRunner } from "@workflo/sandbox";
import { collectDescendants, killPid, killTree, listProcesses, pidAlive } from "../src/process-utils";
import { LocalTestRunner } from "./helpers";

function runner(stdout: string, code = 0): SandboxRunner {
  return { exec: vi.fn().mockResolvedValue({ code, stdout, stderr: "", signal: null }) } as unknown as SandboxRunner;
}

describe("host process verification", () => {
  it("checks live processes and preserves OS permission-denied probe errors", async () => {
    const host = new LocalTestRunner();
    expect(await pidAlive(host, process.pid)).toBe(true);
    if (process.platform === "linux") {
      try {
        process.kill(1, 0);
      } catch (error) {
        expect((error as NodeJS.ErrnoException).code).toBe("EPERM");
        await expect(pidAlive(host, 1)).rejects.toThrow("Process probe failed");
        return;
      }
      expect(await pidAlive(host, 1)).toBe(true);
    }
  });
  it.each([-1, 0, 1.5, NaN, Infinity])("rejects invalid PID %s before issuing a host command", async (pid) => {
    const host = runner("");
    await expect(killTree(host, pid)).rejects.toThrow("Invalid process ID");
    await expect(killPid(host, pid)).rejects.toThrow("Invalid process ID");
    await expect(pidAlive(host, pid)).rejects.toThrow("Invalid process ID");
    await expect(collectDescendants(host, [pid])).rejects.toThrow("Invalid process ID");
    expect(host.exec).not.toHaveBeenCalled();
  });
  it("captures detached descendants, excludes unrelated processes and terminates cycles", async () => {
    const rows = [
      { pid: 500, ppid: 502 },
      { pid: 501, ppid: 500 },
      { pid: 502, ppid: 501 },
      { pid: 600, ppid: 1 },
    ];
    const output = process.platform === "win32"
      ? JSON.stringify(rows.map(({ pid, ppid }) => ({ ProcessId: pid, ParentProcessId: ppid })))
      : rows.map(({ pid, ppid }) => `${pid} ${ppid}`).join("\n");
    expect(await collectDescendants(runner(output), [500])).toEqual([501, 502]);
  });

  it("rejects a failed process snapshot instead of returning an empty tree", async () => {
    await expect(listProcesses(runner("", 1))).rejects.toThrow("snapshot failed");
  });

  it("rejects malformed snapshots instead of omitting unparseable processes", async () => {
    await expect(listProcesses(runner("invalid snapshot"))).rejects.toThrow();
  });

  it("does not treat a failed process probe as proof of absence", async () => {
    await expect(pidAlive(runner("", 1), 500)).rejects.toThrow("probe failed");
  });
});
