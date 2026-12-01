import { execFileSync } from "node:child_process";

/** The app's version, worked out from git, never stored in a file: every commit raises it by 0.001.
 *  The commit that added versioning (the repository's 315th) is 1.000; after x.999 comes (x+1).000.
 *  Uncommitted changes add "+changes". No git (a copy without .git): "unknown".
 *  Amending a commit keeps its number (it replaces the commit, not adds one). */
const FIRST = 315;

function git(args: string[]): string {
  return execFileSync("git", args, { cwd: import.meta.dirname, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
}

export function appVersion(): string {
  try {
    const n = Math.max(0, Number(git(["rev-list", "--count", "HEAD"])) - FIRST);
    const v = `${1 + Math.floor(n / 1000)}.${String(n % 1000).padStart(3, "0")}`;
    return git(["status", "--porcelain"]) ? `${v}+changes` : v;
  } catch {
    return "unknown";
  }
}
