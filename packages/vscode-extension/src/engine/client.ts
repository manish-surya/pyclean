/**
 * EngineClient — thin bridge between the VS Code extension and
 * the PyClean Core Engine (Python package).
 *
 * Operates in two modes:
 *   'native'  — calls `pyclean --json` (Core Engine installed)
 *   'legacy'  — calls Black/Ruff directly (v0.2.x behaviour, no package needed)
 *
 * The extension auto-detects which mode to use. Existing users
 * who haven't installed the Python package keep working unchanged.
 */

import { spawn } from 'child_process';
import * as vscode from 'vscode';
import type { EngineBatchResult, EngineResult } from './protocol';

export type EngineMode = 'native' | 'legacy';

export class EngineClient {
  private _mode: EngineMode | undefined;

  // ─── Mode detection ────────────────────────────────────────────────────────

  async getMode(): Promise<EngineMode> {
    if (this._mode) return this._mode;
    const python = await this._resolvePython();
    this._mode = await this._detectMode(python);
    return this._mode;
  }

  private async _detectMode(python: string): Promise<EngineMode> {
    const result = await this._run(python, ['-m', 'pyclean', '--version'], 5000);
    return result.exitCode === 0 ? 'native' : 'legacy';
  }

  // ─── Native mode (Core Engine) ─────────────────────────────────────────────

  async runCommand(
    command: string,
    args: string[],
    extraArgs: string[] = []
  ): Promise<EngineBatchResult | EngineResult | null> {
    const python = await this._resolvePython();
    const mode = await this.getMode();

    if (mode !== 'native') return null;

    const cmd = ['-m', 'pyclean', command, '--json', ...args, ...extraArgs];
    const result = await this._run(python, cmd, this._timeoutMs());

    if (result.exitCode === 127) return null; // not found
    try {
      return JSON.parse(result.stdout);
    } catch {
      return null;
    }
  }

  async formatCode(
    code: string,
    tempFilePath: string,
    checkOnly = false
  ): Promise<EngineResult | null> {
    const python = await this._resolvePython();
    const mode = await this.getMode();

    if (mode !== 'native') return null;

    const args = ['-m', 'pyclean', 'clean', '--json', tempFilePath];
    if (checkOnly) args.push('--check');

    const result = await this._run(python, args, this._timeoutMs());
    try {
      const parsed = JSON.parse(result.stdout);
      // The batch result wraps individual results
      if (parsed.results?.length) return parsed.results[0];
      return parsed;
    } catch {
      return null;
    }
  }

  async lintFile(filePath: string): Promise<EngineResult | null> {
    const python = await this._resolvePython();
    const mode = await this.getMode();
    if (mode !== 'native') return null;

    const result = await this._run(
      python,
      ['-m', 'pyclean', 'lint', '--json', filePath],
      this._timeoutMs()
    );
    try {
      const parsed = JSON.parse(result.stdout);
      if (parsed.results?.length) return parsed.results[0];
      return parsed;
    } catch {
      return null;
    }
  }

  // ─── Helpers ───────────────────────────────────────────────────────────────

  async _resolvePython(): Promise<string> {
    const cfg = vscode.workspace.getConfiguration('pyclean');
    const userPref: string = cfg.get('pythonPath', 'auto');
    if (userPref && userPref.trim() !== 'auto') return userPref.trim();

    // Try VS Code Python extension
    try {
      const pyExt = vscode.extensions.getExtension('ms-python.python');
      if (pyExt) {
        await pyExt.activate();
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const api: any = pyExt.exports;
        const interp: string | undefined =
          api?.settings?.getExecutionDetails?.()?.execCommand?.[0] ??
          api?.settings?.defaultInterpreterPath;
        if (interp?.trim()) return interp.trim();
      }
    } catch { /* fall through */ }

    for (const candidate of ['python3', 'python']) {
      const r = await this._run(candidate, ['--version'], 3000);
      if (r.exitCode === 0) return candidate;
    }

    throw new Error(
      'Cannot find Python. Set "pyclean.pythonPath" in Settings.'
    );
  }

  private _timeoutMs(): number {
    return vscode.workspace.getConfiguration('pyclean').get<number>('timeoutMs', 30_000);
  }

  private _run(
    cmd: string,
    args: string[],
    timeoutMs: number
  ): Promise<{ exitCode: number; stdout: string; stderr: string }> {
    return new Promise(resolve => {
      let stdout = '';
      let stderr = '';

      const child = spawn(cmd, args, {
        shell: false,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
      });

      const timer = setTimeout(() => {
        child.kill('SIGKILL');
        resolve({ exitCode: -1, stdout, stderr: `Timed out after ${timeoutMs}ms` });
      }, timeoutMs);

      child.stdout.on('data', (c: Buffer) => (stdout += c.toString()));
      child.stderr.on('data', (c: Buffer) => (stderr += c.toString()));
      child.on('error', () => { clearTimeout(timer); resolve({ exitCode: 127, stdout, stderr }); });
      child.on('close', code => { clearTimeout(timer); resolve({ exitCode: code ?? 0, stdout, stderr }); });
    });
  }
}

/** Singleton used across the extension. */
export const engineClient = new EngineClient();
