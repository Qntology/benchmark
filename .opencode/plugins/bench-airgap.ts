// benchmark/.opencode/plugins/bench-airgap.ts
// Runtime air-gap guard for OpenCode V1 and V2.
// V2 reads the default export's id + setup(ctx) and registers ctx.tool.hook("execute.before").
// V1 reads server() and returns the "tool.execute.before" hook.

import { existsSync } from "node:fs"
import { isAbsolute, resolve, sep } from "node:path"

type ToolArgs = Record<string, unknown> | unknown[] | unknown

const FORBIDDEN_TOKENS = [
  "rubric_trees_probe",
  "reference_trajectories",
  "eval_scripts",
  "evaluation_scripts",
  "osunlp/Mind2Web-2",
  "osworld_v2_tasks",
  "cargo tauri dev",
  "--device cpu",
]

const FORBIDDEN_PATTERNS: RegExp[] = [
  /rubric_trees_probe/i,
  /reference_trajectories/i,
  /eval_scripts/i,
  /evaluation_scripts/i,
  /osunlp\/mind2web-2/i,
  /osworld_v2_tasks/i,
  /cargo\s+tauri\s+dev/i,
  /--device(?:\s+|=)cpu/i,
]

const EDIT_TOOLS = new Set([
  "edit",
  "write",
  "patch",
  "multiedit",
  "apply_patch",
  "create",
  "delete",
  "move",
  "rename",
])

const SHELL_TOOLS = new Set([
  "shell",
  "bash",
  "sh",
  "zsh",
  "powershell",
  "pwsh",
  "cmd",
  "terminal",
])

function collectStrings(value: unknown, out: string[], seen: WeakSet<object>): void {
  if (typeof value === "string") {
    out.push(value)
    return
  }
  if (typeof value === "number" || typeof value === "boolean") {
    out.push(String(value))
    return
  }
  if (value === null || value === undefined || typeof value !== "object") return
  if (seen.has(value)) return
  seen.add(value)
  if (Array.isArray(value)) {
    for (const item of value) collectStrings(item, out, seen)
    return
  }
  for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
    out.push(key)
    collectStrings(item, out, seen)
  }
}

function assertNoForbiddenArgs(args: ToolArgs): void {
  const strings: string[] = []
  collectStrings(args, strings, new WeakSet<object>())
  const normalized = strings.map((item) => item.replace(/\\/g, "/").toLowerCase())
  const joined = normalized.join(" ")
  const loweredTokens = FORBIDDEN_TOKENS.map((token) => token.replace(/\\/g, "/").toLowerCase())
  if (
    loweredTokens.some((token) => normalized.some((item) => item.includes(token)) || joined.includes(token)) ||
    FORBIDDEN_PATTERNS.some((pattern) => normalized.some((item) => pattern.test(item)) || pattern.test(joined))
  ) {
    // Deliberately static error text: never interpolate untrusted tool arguments.
    throw new Error(
      "bench-airgap: blocked tool call: arguments reference a forbidden benchmark-integrity path, dataset, or command pattern",
    )
  }
}

function isEditTool(tool: string): boolean {
  const name = tool.trim().toLowerCase()
  return EDIT_TOOLS.has(name) || name.endsWith("_edit") || name.endsWith("_write") || name.endsWith("_patch")
}

function isShellTool(tool: string): boolean {
  const name = tool.trim().toLowerCase()
  return SHELL_TOOLS.has(name) || name.endsWith("_shell") || name.endsWith("_bash")
}

function pathCandidates(raw: string, baseDir: string): string[] {
  const candidates = new Set<string>()
  const cleaned = raw.trim().replace(/^["']|["']$/g, "")
  if (!cleaned) return []
  candidates.add(resolve(baseDir, cleaned))
  candidates.add(resolve(baseDir, "..", cleaned))
  if (isAbsolute(cleaned)) {
    candidates.add(resolve(cleaned))
  }
  return [...candidates]
}

function looksInside(target: string, root: string): boolean {
  const foldCase = process.platform === "win32" || /^[A-Za-z]:/.test(root) || root.includes("\\")
  const normalize = (value: string) => {
    const resolved = resolve(value).replace(/[\\/]+$/, "")
    return foldCase ? resolved.toLowerCase() : resolved
  }
  const t = normalize(target)
  const r = normalize(root)
  return t === r || t.startsWith(r + sep) || t.startsWith(r + "/")
}

function resolveActiveRepoRoot(raw: string, baseDir: string): string {
  const cleaned = raw.trim()
  const slashForm = cleaned.replace(/\\/g, "/").replace(/\/+$/, "")
  if (isAbsolute(cleaned) || slashForm.startsWith(".") || slashForm.includes("/")) {
    return resolve(baseDir, cleaned)
  }
  const local = resolve(baseDir, cleaned)
  const sibling = resolve(baseDir, "..", cleaned)
  if (existsSync(local)) return local
  if (existsSync(sibling)) return sibling
  if (resolve(baseDir).split(/[\\/]/).pop()?.toLowerCase() === cleaned.toLowerCase()) {
    return resolve(baseDir)
  }
  return sibling
}

function collectPathTargets(args: ToolArgs): string[] {
  const targets: string[] = []
  const seen = new WeakSet<object>()
  const pathKey = /(file.?path|path|target|file|files|edits|locations)$/i
  const visit = (value: unknown, keyHint: string | null): void => {
    if (typeof value === "string") {
      if (keyHint && pathKey.test(keyHint)) targets.push(value)
      return
    }
    if (value === null || value === undefined || typeof value !== "object") return
    if (seen.has(value)) return
    seen.add(value)
    if (Array.isArray(value)) {
      for (const item of value) visit(item, keyHint)
      return
    }
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      visit(item, key)
    }
  }
  visit(args, null)
  return targets
}

function assertEditInsideActiveRepo(args: ToolArgs, baseDir: string, activeRepo: string): void {
  const root = resolveActiveRepoRoot(activeRepo, baseDir)
  const targets = collectPathTargets(args)
  if (targets.length === 0) {
    // Fail closed when the edit target cannot be established.
    throw new Error(
      "bench-airgap: blocked edit: target path is outside BENCHLOOP_ACTIVE_LEVER_REPO",
    )
  }
  for (const target of targets) {
    const candidates = pathCandidates(target, baseDir)
    if (!candidates.some((candidate) => looksInside(candidate, root))) {
      // Deliberately static error text: never interpolate untrusted tool arguments.
      throw new Error(
        "bench-airgap: blocked edit: target path is outside BENCHLOOP_ACTIVE_LEVER_REPO",
      )
    }
  }
}

export function guardToolCall(
  tool: unknown,
  args: ToolArgs,
  env: Record<string, string | undefined> = process.env,
  baseDir: string = process.cwd(),
): void {
  const toolName = typeof tool === "string" ? tool : ""

  assertNoForbiddenArgs(args)

  const track = (env.BENCHLOOP_TRACK ?? "").trim().toUpperCase()
  if (track === "OFFICIAL_LOOP_R" && (isEditTool(toolName) || isShellTool(toolName))) {
    throw new Error(
      "bench-airgap: blocked tool call: edits and shell commands are disabled while BENCHLOOP_TRACK=OFFICIAL_LOOP_R",
    )
  }

  const activeRepo = (env.BENCHLOOP_ACTIVE_LEVER_REPO ?? "").trim()
  if (activeRepo && isEditTool(toolName)) {
    assertEditInsideActiveRepo(args, baseDir, activeRepo)
  }
}

const benchAirgapPlugin = {
  id: "bench-airgap",
  async setup(ctx: {
    location?: { directory?: string }
    tool?: { hook?: (name: string, callback: (event: any) => Promise<void> | void) => Promise<unknown> }
  }): Promise<void> {
    const baseDir = ctx?.location?.directory ?? process.cwd()
    if (ctx?.tool?.hook) {
      await ctx.tool.hook("execute.before", async (event: any) => {
        guardToolCall(event?.tool, event?.input ?? event?.args ?? {}, process.env, baseDir)
      })
    }
  },
  async server(): Promise<{
    "tool.execute.before": (input: any, output: any) => Promise<void>
  }> {
    return {
      "tool.execute.before": async (input: any, output: any) => {
        const baseDir = input?.directory ?? process.cwd()
        guardToolCall(input?.tool, output?.args ?? input?.args ?? {}, process.env, baseDir)
      },
    }
  },
}

export const BenchAirgapPlugin = benchAirgapPlugin
export default benchAirgapPlugin
