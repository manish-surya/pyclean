/**
 * DashboardPanel — VS Code Project Health Dashboard.
 *
 * Opens as a Webview panel and displays:
 *  - Animated health score ring
 *  - Category breakdown bars (Formatting, Linting, Type Safety, Security, Dead Code)
 *  - Quick-action grid (Clean, Fix, Lint, Modernize, Doctor, Deps)
 *  - Recommendations list
 *  - Auto-refresh on file save
 */

import * as vscode from 'vscode';
import { engineClient } from '../../engine/client';

interface CategoryScore {
  name: string;
  score: number;
  weight: number;
  issues: number;
  total: number;
  label: string;
  details: string;
}

interface HealthData {
  overall_score: number;
  overall_label: string;
  files_scanned: number;
  duration_ms: number;
  categories: CategoryScore[];
  recommendations: string[];
  generated_at: string;
}

export class DashboardPanel {
  public static readonly viewType = 'pyclean.dashboard';
  private static instance: DashboardPanel | undefined;

  private readonly _panel: vscode.WebviewPanel;
  private readonly _extensionUri: vscode.Uri;
  private _disposables: vscode.Disposable[] = [];
  private _loading = false;

  // ─── Static factory ────────────────────────────────────────────────────────

  public static createOrShow(extensionUri: vscode.Uri): void {
    const column = vscode.window.activeTextEditor
      ? vscode.ViewColumn.Beside
      : vscode.ViewColumn.One;

    if (DashboardPanel.instance) {
      DashboardPanel.instance._panel.reveal(column);
      DashboardPanel.instance._refresh();
      return;
    }

    const panel = vscode.window.createWebviewPanel(
      DashboardPanel.viewType,
      'PyClean Dashboard',
      column,
      {
        enableScripts: true,
        retainContextWhenHidden: true,
      }
    );

    DashboardPanel.instance = new DashboardPanel(panel, extensionUri);
  }

  // ─── Constructor ───────────────────────────────────────────────────────────

  private constructor(panel: vscode.WebviewPanel, extensionUri: vscode.Uri) {
    this._panel = panel;
    this._extensionUri = extensionUri;

    this._panel.onDidDispose(() => this._dispose(), null, this._disposables);

    // Handle messages from the webview
    this._panel.webview.onDidReceiveMessage(
      async (msg: { command: string; args?: string[] }) => {
        switch (msg.command) {
          case 'refresh':
            await this._refresh();
            break;
          case 'runCommand':
            this._openTerminal(msg.args ?? []);
            break;
          case 'openSettings':
            vscode.commands.executeCommand('workbench.action.openSettings', 'pyclean');
            break;
        }
      },
      null,
      this._disposables
    );

    // Auto-refresh on Python file save
    this._disposables.push(
      vscode.workspace.onDidSaveTextDocument(doc => {
        if (doc.languageId === 'python') {
          this._refresh();
        }
      })
    );

    this._panel.webview.html = this._loadingHtml();
    this._refresh();
  }

  // ─── Data fetching ─────────────────────────────────────────────────────────

  private async _refresh(): Promise<void> {
    if (this._loading) return;
    this._loading = true;
    this._panel.webview.html = this._loadingHtml();

    try {
      const root = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath ?? '.';
      const mode = await engineClient.getMode();

      if (mode === 'legacy') {
        this._panel.webview.html = this._legacyHtml();
        return;
      }

      const data = await this._fetchHealth(root);
      const depsData = await this._fetchDeps(root);
      this._panel.webview.html = this._buildHtml(data, depsData);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      this._panel.webview.html = this._errorHtml(msg);
    } finally {
      this._loading = false;
    }
  }

  private async _fetchHealth(root: string): Promise<HealthData | null> {
    const result = await engineClient.runCommand('health', [root]);
    if (!result) return null;
    return result as unknown as HealthData;
  }

  private async _fetchDeps(root: string): Promise<{ outdated_count: number; summary: string } | null> {
    const result = await engineClient.runCommand('deps', [root]);
    if (!result) return null;
    return result as unknown as { outdated_count: number; summary: string };
  }

  // ─── HTML rendering ────────────────────────────────────────────────────────

  private _buildHtml(health: HealthData | null, deps: { outdated_count: number; summary: string } | null): string {
    const score = health?.overall_score ?? 0;
    const label = health?.overall_label ?? 'Unknown';
    const categories = health?.categories ?? [];
    const recs = health?.recommendations ?? [];
    const filesScanned = health?.files_scanned ?? 0;
    const durationMs = health?.duration_ms ?? 0;
    const outdated = deps?.outdated_count ?? 0;
    const depsSummary = deps?.summary ?? '';

    const scoreColor = score >= 85 ? '#4ec9b0' : score >= 70 ? '#e9c46a' : score >= 50 ? '#f4a261' : '#e76f51';
    const scoreCircumference = 2 * Math.PI * 54; // r=54
    const scoreDash = (score / 100) * scoreCircumference;

    const categoryRows = categories.map(cat => {
      const catColor = cat.score >= 85 ? '#4ec9b0' : cat.score >= 70 ? '#e9c46a' : cat.score >= 50 ? '#f4a261' : '#e76f51';
      const barWidth = Math.round(cat.score);
      return `
        <div class="category-row">
          <div class="cat-name">${cat.name}</div>
          <div class="cat-bar-wrap">
            <div class="cat-bar" style="width:${barWidth}%; background:${catColor}"></div>
          </div>
          <div class="cat-score" style="color:${catColor}">${Math.round(cat.score)}</div>
          <div class="cat-label" style="color:${catColor}">${cat.label}</div>
          <div class="cat-details">${cat.details}</div>
        </div>`;
    }).join('\n');

    const recItems = recs.length > 0
      ? recs.map(r => `<li class="rec-item">💡 ${r}</li>`).join('\n')
      : '<li class="rec-item no-recs">✅ No recommendations — your project looks great!</li>';

    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PyClean Dashboard</title>
  <style>
    :root {
      --bg: var(--vscode-editor-background, #1e1e1e);
      --surface: var(--vscode-sideBar-background, #252526);
      --border: var(--vscode-panel-border, #3c3c3c);
      --text: var(--vscode-editor-foreground, #d4d4d4);
      --text-dim: var(--vscode-descriptionForeground, #858585);
      --accent: var(--vscode-button-background, #0e639c);
      --accent-hover: var(--vscode-button-hoverBackground, #1177bb);
      --btn-fg: var(--vscode-button-foreground, #fff);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: var(--vscode-font-family, 'Segoe UI', sans-serif);
      font-size: 13px;
      background: var(--bg);
      color: var(--text);
      padding: 16px;
    }

    h2 { font-size: 15px; font-weight: 600; margin-bottom: 12px; }
    h3 { font-size: 13px; font-weight: 600; margin-bottom: 8px; color: var(--text-dim); text-transform: uppercase; letter-spacing: .06em; }

    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
    }
    .header-title { display: flex; align-items: center; gap: 8px; }
    .header-title h1 { font-size: 16px; font-weight: 700; }
    .header-title .version { font-size: 11px; color: var(--text-dim); }
    .btn-refresh {
      background: none; border: 1px solid var(--border); color: var(--text-dim);
      padding: 4px 10px; border-radius: 4px; cursor: pointer; font-size: 12px;
    }
    .btn-refresh:hover { background: var(--surface); color: var(--text); }

    /* Score hero */
    .hero { display: flex; gap: 20px; margin-bottom: 20px; align-items: center; }
    .score-ring { position: relative; width: 130px; height: 130px; flex-shrink: 0; }
    .score-ring svg { transform: rotate(-90deg); }
    .score-ring .track { fill: none; stroke: var(--border); stroke-width: 8; }
    .score-ring .fill { fill: none; stroke-width: 8; stroke-linecap: round;
      transition: stroke-dasharray 1.2s cubic-bezier(.4,0,.2,1);
      stroke: ${scoreColor};
      stroke-dasharray: ${scoreDash} ${scoreCircumference};
    }
    .score-center {
      position: absolute; inset: 0; display: flex; flex-direction: column;
      align-items: center; justify-content: center;
    }
    .score-number { font-size: 28px; font-weight: 700; color: ${scoreColor}; }
    .score-label { font-size: 11px; color: var(--text-dim); }

    .hero-info { flex: 1; }
    .hero-info .overall-label { font-size: 22px; font-weight: 700; color: ${scoreColor}; margin-bottom: 6px; }
    .hero-info .meta { color: var(--text-dim); font-size: 12px; line-height: 1.8; }

    /* Categories */
    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 14px; margin-bottom: 14px; }

    .category-row {
      display: grid;
      grid-template-columns: 110px 1fr 46px 80px auto;
      align-items: center;
      gap: 8px;
      padding: 5px 0;
      border-bottom: 1px solid var(--border);
    }
    .category-row:last-child { border-bottom: none; }
    .cat-name { font-weight: 500; font-size: 12px; }
    .cat-bar-wrap { background: var(--border); border-radius: 3px; height: 6px; overflow: hidden; }
    .cat-bar { height: 100%; border-radius: 3px; transition: width .8s ease; }
    .cat-score { font-size: 12px; font-weight: 600; text-align: right; }
    .cat-label { font-size: 11px; }
    .cat-details { font-size: 11px; color: var(--text-dim); }

    /* Quick actions */
    .actions-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .action-btn {
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      gap: 4px; padding: 10px 6px;
      background: var(--surface); border: 1px solid var(--border); border-radius: 6px;
      cursor: pointer; color: var(--text); font-size: 12px; font-weight: 500;
      transition: background .15s, border-color .15s;
    }
    .action-btn:hover { background: var(--accent); border-color: var(--accent); color: var(--btn-fg); }
    .action-btn .icon { font-size: 18px; }
    .action-btn .desc { font-size: 10px; color: var(--text-dim); text-align: center; }
    .action-btn:hover .desc { color: rgba(255,255,255,.7); }

    /* Deps badge */
    .deps-badge {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 2px 8px; border-radius: 10px; font-size: 11px; margin-top: 6px;
    }
    .deps-outdated { background: rgba(231,111,81,.15); color: #e76f51; border: 1px solid rgba(231,111,81,.3); }
    .deps-ok { background: rgba(78,201,176,.1); color: #4ec9b0; border: 1px solid rgba(78,201,176,.25); }

    /* Recs */
    .rec-list { list-style: none; display: flex; flex-direction: column; gap: 7px; }
    .rec-item { font-size: 12px; line-height: 1.5; padding: 8px 10px; border-radius: 4px; background: rgba(255,255,255,.03); border-left: 3px solid var(--accent); }
    .rec-item.no-recs { border-left-color: #4ec9b0; color: var(--text-dim); }

    /* Footer */
    .footer { margin-top: 16px; font-size: 11px; color: var(--text-dim); text-align: center; }
  </style>
</head>
<body>

  <div class="header">
    <div class="header-title">
      <h1>🐍 PyClean</h1>
      <span class="version">v0.5.0 · Dashboard</span>
    </div>
    <button class="btn-refresh" onclick="sendMsg('refresh')">⟳ Refresh</button>
  </div>

  <!-- Hero -->
  <div class="hero">
    <div class="score-ring">
      <svg viewBox="0 0 120 120" width="130" height="130">
        <circle class="track" cx="60" cy="60" r="54" />
        <circle class="fill" cx="60" cy="60" r="54" />
      </svg>
      <div class="score-center">
        <div class="score-number">${Math.round(score)}</div>
        <div class="score-label">/ 100</div>
      </div>
    </div>
    <div class="hero-info">
      <div class="overall-label">${label}</div>
      <div class="meta">
        ${filesScanned} file(s) scanned<br>
        Completed in ${durationMs}ms<br>
        ${depsSummary ? depsSummary : ''}
      </div>
      ${outdated > 0
        ? `<div class="deps-badge deps-outdated">⚠ ${outdated} outdated package(s)</div>`
        : depsSummary
          ? `<div class="deps-badge deps-ok">✓ Dependencies up to date</div>`
          : ''
      }
    </div>
  </div>

  <!-- Categories -->
  <div class="card">
    <h3>Category Breakdown</h3>
    ${categoryRows || '<div style="color:var(--text-dim);font-size:12px;padding:8px 0">No data available. Run <code>pip install pyclean</code> first.</div>'}
  </div>

  <!-- Quick Actions -->
  <div class="card">
    <h3>Quick Actions</h3>
    <div class="actions-grid">
      <button class="action-btn" onclick="run('clean', ['.'])">
        <span class="icon">✨</span>
        <span>Clean</span>
        <span class="desc">Format &amp; fix</span>
      </button>
      <button class="action-btn" onclick="run('fix', ['.'])">
        <span class="icon">🔧</span>
        <span>Fix</span>
        <span class="desc">Auto-fix lint</span>
      </button>
      <button class="action-btn" onclick="run('lint', ['.'])">
        <span class="icon">🔍</span>
        <span>Lint</span>
        <span class="desc">Check issues</span>
      </button>
      <button class="action-btn" onclick="run('modernize', ['.'])">
        <span class="icon">⬆</span>
        <span>Modernize</span>
        <span class="desc">Upgrade syntax</span>
      </button>
      <button class="action-btn" onclick="run('doctor', [])">
        <span class="icon">🩺</span>
        <span>Doctor</span>
        <span class="desc">Check tools</span>
      </button>
      <button class="action-btn" onclick="run('deps', ['.'])">
        <span class="icon">📦</span>
        <span>Deps</span>
        <span class="desc">Check packages</span>
      </button>
    </div>
  </div>

  <!-- Recommendations -->
  <div class="card">
    <h3>Recommendations</h3>
    <ul class="rec-list">${recItems}</ul>
  </div>

  <div class="footer">PyClean — The Python Code Quality Platform</div>

  <script>
    const vscode = acquireVsCodeApi();

    function sendMsg(command, args) {
      vscode.postMessage({ command, args: args ?? [] });
    }

    function run(cmd, args) {
      vscode.postMessage({ command: 'runCommand', args: ['pyclean', cmd, ...args] });
    }
  </script>
</body>
</html>`;
  }

  private _loadingHtml(): string {
    return `<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
  body { background: var(--vscode-editor-background); color: var(--vscode-editor-foreground);
    font-family: var(--vscode-font-family,'Segoe UI',sans-serif);
    display: flex; align-items: center; justify-content: center; height: 100vh; flex-direction: column; gap: 16px; }
  .spinner { width: 40px; height: 40px; border: 3px solid #3c3c3c; border-top-color: #0e639c; border-radius: 50%; animation: spin 0.8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
</style></head><body>
  <div class="spinner"></div>
  <div>Running health checks…</div>
</body></html>`;
  }

  private _legacyHtml(): string {
    return `<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
  body { background: var(--vscode-editor-background); color: var(--vscode-editor-foreground);
    font-family: var(--vscode-font-family,'Segoe UI',sans-serif); padding: 24px; }
  .tip { background: var(--vscode-sideBar-background); border: 1px solid var(--vscode-panel-border);
    border-radius: 6px; padding: 16px; margin-top: 12px; }
  code { background: rgba(255,255,255,.06); padding: 2px 5px; border-radius: 3px; font-size: 12px; }
</style></head><body>
  <h2>🐍 PyClean Dashboard</h2>
  <div class="tip">
    <p>The dashboard requires the <strong>PyClean Python package</strong>.</p>
    <p style="margin-top:8px">Install it with:</p>
    <p style="margin-top:6px"><code>pip install pyclean</code></p>
    <p style="margin-top:8px; color:#858585; font-size:12px">Then reload VS Code and reopen this panel.</p>
  </div>
</body></html>`;
  }

  private _errorHtml(message: string): string {
    return `<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
  body { background:var(--vscode-editor-background); color:var(--vscode-editor-foreground);
    font-family:var(--vscode-font-family,'Segoe UI',sans-serif); padding:24px; }
  .err { background: rgba(231,111,81,.1); border: 1px solid rgba(231,111,81,.4);
    border-radius:6px; padding:16px; margin-top:12px; color:#e76f51; font-size:12px; }
  button { margin-top:12px; padding:6px 14px; background:var(--vscode-button-background);
    color:var(--vscode-button-foreground); border:none; border-radius:4px; cursor:pointer; }
</style></head><body>
  <h2>⚠ Dashboard Error</h2>
  <div class="err">${message}</div>
  <script>const vscode = acquireVsCodeApi();</script>
  <button onclick="vscode.postMessage({command:'refresh'})">Retry</button>
</body></html>`;
  }

  private _openTerminal(args: string[]): void {
    const t = vscode.window.createTerminal({ name: 'PyClean' });
    t.show();
    t.sendText(args.join(' '));
  }

  // ─── Lifecycle ─────────────────────────────────────────────────────────────

  private _dispose(): void {
    DashboardPanel.instance = undefined;
    this._panel.dispose();
    for (const d of this._disposables) d.dispose();
    this._disposables = [];
  }
}
