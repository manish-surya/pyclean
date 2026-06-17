/**
 * pythonTools.ts
 *
 * Safe local Python tooling for PyClean.
 *
 * Security/design notes:
 * - Never uses shell execution.
 * - Never executes the user's Python code.
 * - Syntax validation uses py_compile only.
 * - Formatting happens on a private temp file.
 * - Ruff/Black run with a safe cwd and isolated Ruff cache to avoid /.ruff_cache errors.
 */

import * as vscode from 'vscode';
import { spawn } from 'child_process';
import * as fs from 'fs/promises';
import * as os from 'os';
import * as path from 'path';

interface RunResult {
  code: number | null;
  stdout: string;
  stderr: string;
}

export interface CheckResult {
  ok: boolean;
  details: string;
}

interface TempPyFile {
  dir: string;
  filePath: string;
  cacheDir: string;
  cleanup: () => Promise<void>;
}

interface RunOptions {
  cwd?: string;
  env?: NodeJS.ProcessEnv;
}

function cfg<T>(key: string, fallback: T): T {
  return vscode.workspace.getConfiguration('pyclean').get<T>(key, fallback);
}

async function resolvePython(): Promise<string> {
  const userPref = cfg<string>('pythonPath', 'auto');
  if (userPref && userPref.trim() !== '' && userPref.trim() !== 'auto') {
    return userPref.trim();
  }

  try {
    const pyExt = vscode.extensions.getExtension('ms-python.python');
    if (pyExt) {
      await pyExt.activate();
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const api: any = pyExt.exports;
      const interpreter: string | undefined =
        api?.settings?.getExecutionDetails?.()?.execCommand?.[0] ??
        api?.settings?.defaultInterpreterPath;

      if (interpreter && interpreter.trim() !== '') {
        return interpreter.trim();
      }
    }
  } catch {
    // Fall through. Python extension may not be installed or active.
  }

  for (const candidate of ['python3', 'python']) {
    const result = await run(candidate, ['--version'], { cwd: os.tmpdir() }).catch(() => null);
    if (result && result.code === 0) {
      return candidate;
    }
  }

  throw new Error(
    'Cannot find Python. Set "pyclean.pythonPath" in Settings, or install the VS Code Python extension and select an interpreter.'
  );
}

export async function ensureToolsAvailable(out: vscode.OutputChannel): Promise<void> {
  const python = await resolvePython();
  out.appendLine(`Using Python: ${python}`);

  const safeEnv = createSafeEnv(path.join(os.tmpdir(), 'pyclean-tool-check-cache'));

  const [blackResult, ruffResult] = await Promise.all([
    run(python, ['-m', 'black', '--version'], { cwd: os.tmpdir(), env: safeEnv }),
    run(python, ['-m', 'ruff', '--version'], { cwd: os.tmpdir(), env: safeEnv }),
  ]);

  if (blackResult.code !== 0) {
    throw new Error(
      `Black not found. Install it:\n  ${python} -m pip install black\n` +
        `(stderr: ${blackResult.stderr.trim() || '—'})`
    );
  }

  if (ruffResult.code !== 0) {
    throw new Error(
      `Ruff not found. Install it:\n  ${python} -m pip install ruff\n` +
        `(stderr: ${ruffResult.stderr.trim() || '—'})`
    );
  }

  out.appendLine(`black  ${(blackResult.stdout + blackResult.stderr).trim().split('\n')[0]}`);
  out.appendLine(`ruff   ${(ruffResult.stdout + ruffResult.stderr).trim().split('\n')[0]}`);
}

export async function checkSyntaxOnly(code: string, out: vscode.OutputChannel): Promise<CheckResult> {
  const python = await resolvePython();
  const tmp = await createTempPy(code);

  try {
    const result = await run(python, ['-m', 'py_compile', tmp.filePath], {
      cwd: tmp.dir,
      env: createSafeEnv(tmp.cacheDir),
    });

    if (result.code !== 0) {
      const details = (result.stderr + result.stdout).trim();
      const cleaned = details.replace(/File ".*?input\.py"/g, 'File "<input>"');
      out.appendLine('Syntax check FAILED:');
      out.appendLine(cleaned);
      return { ok: false, details: cleaned };
    }

    out.appendLine('Syntax check passed ✔');
    return { ok: true, details: 'OK' };
  } finally {
    await tmp.cleanup();
  }
}

export async function checkPythonFull(code: string, out: vscode.OutputChannel): Promise<CheckResult> {
  const python = await resolvePython();
  const tmp = await createTempPy(code);

  try {
    const env = createSafeEnv(tmp.cacheDir);

    const syntax = await run(python, ['-m', 'py_compile', tmp.filePath], { cwd: tmp.dir, env });
    if (syntax.code !== 0) {
      const details = (syntax.stderr + syntax.stdout)
        .trim()
        .replace(/File ".*?input\.py"/g, 'File "<input>"');
      out.appendLine('Syntax check FAILED:');
      out.appendLine(details);
      return { ok: false, details };
    }
    out.appendLine('Syntax check passed ✔');

    const lineLen = String(cfg<number>('lineLength', 88));
    const ruff = await run(
      python,
      ['-m', 'ruff', 'check', '--no-cache', '--line-length', lineLen, tmp.filePath],
      { cwd: tmp.dir, env }
    );

    if (ruff.code !== 0) {
      const details = (ruff.stdout + ruff.stderr).trim().replace(/\S*input\.py/g, '<input>');
      out.appendLine('Ruff lint issues found:');
      out.appendLine(details);
      return { ok: false, details };
    }

    out.appendLine('Ruff check passed ✔');
    return { ok: true, details: 'OK' };
  } finally {
    await tmp.cleanup();
  }
}

export async function formatPython(code: string, out: vscode.OutputChannel): Promise<string> {
  const python = await resolvePython();
  const lineLen = String(cfg<number>('lineLength', 88));
  const runRuff = cfg<boolean>('runRuffFix', true);
  const tmp = await createTempPy(code);

  try {
    const env = createSafeEnv(tmp.cacheDir);

    if (runRuff) {
      const ruffFix = await run(
        python,
        ['-m', 'ruff', 'check', '--fix', '--no-cache', '--line-length', lineLen, tmp.filePath],
        { cwd: tmp.dir, env }
      );

      if (ruffFix.code !== 0 && ruffFix.code !== 1) {
        throw new Error(`ruff --fix exited with code ${ruffFix.code}: ${(ruffFix.stderr + ruffFix.stdout).trim()}`);
      }

      const ruffMsg = (ruffFix.stdout + ruffFix.stderr).trim();
      if (ruffMsg) {
        out.appendLine(`ruff: ${ruffMsg.replace(/\S*input\.py/g, '<input>')}`);
      } else {
        out.appendLine('ruff: no autofixable lint issues ✔');
      }
    }

    const black = await run(
      python,
      ['-m', 'black', '--quiet', '--line-length', lineLen, tmp.filePath],
      { cwd: tmp.dir, env }
    );

    if (black.code !== 0) {
      throw new Error(`black failed: ${(black.stderr + black.stdout).trim()}`);
    }

    out.appendLine('black: formatted ✔');
    return await fs.readFile(tmp.filePath, 'utf8');
  } finally {
    await tmp.cleanup();
  }
}

async function createTempPy(code: string): Promise<TempPyFile> {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'pyclean-'));
  const cacheDir = path.join(dir, '.ruff_cache');
  const filePath = path.join(dir, 'input.py');

  await fs.mkdir(cacheDir, { recursive: true });
  await fs.writeFile(filePath, code, { encoding: 'utf8', mode: 0o600 });

  return {
    dir,
    filePath,
    cacheDir,
    cleanup: () => fs.rm(dir, { recursive: true, force: true }),
  };
}

function createSafeEnv(cacheDir: string): NodeJS.ProcessEnv {
  return {
    ...process.env,
    RUFF_CACHE_DIR: cacheDir,
    // Some tools inspect HOME. Keep it writable for extension subprocesses.
    HOME: process.env.HOME || os.tmpdir(),
  };
}

function run(command: string, args: string[], options: RunOptions = {}): Promise<RunResult> {
  const timeoutMs = cfg<number>('timeoutMs', 15_000);

  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      shell: false,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
      cwd: options.cwd || os.tmpdir(),
      env: options.env || process.env,
    });

    let stdout = '';
    let stderr = '';

    const timer = setTimeout(() => {
      child.kill('SIGKILL');
      reject(new Error(`Timed out after ${timeoutMs}ms: ${command} ${args.join(' ')}`));
    }, timeoutMs);

    child.stdout.on('data', (chunk: Buffer) => {
      stdout += chunk.toString();
    });

    child.stderr.on('data', (chunk: Buffer) => {
      stderr += chunk.toString();
    });

    child.on('error', err => {
      clearTimeout(timer);
      reject(err);
    });

    child.on('close', code => {
      clearTimeout(timer);
      resolve({ code, stdout, stderr });
    });
  });
}
