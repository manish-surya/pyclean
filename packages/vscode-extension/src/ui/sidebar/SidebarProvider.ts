import * as vscode from 'vscode';

/**
 * Enhanced PyClean Sidebar.
 *
 * Shows project health score, quick actions, and pending review items.
 * Degrades gracefully when the Core Engine is not installed.
 */
export class PyCleanSidebarProvider implements vscode.WebviewViewProvider {
  public static readonly viewType = 'pycleanSidebar';

  constructor(
    private readonly extensionUri: vscode.Uri,
    private readonly context: vscode.ExtensionContext
  ) {}

  resolveWebviewView(webviewView: vscode.WebviewView): void {
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [this.extensionUri],
    };

    webviewView.webview.html = this._html(webviewView.webview);

    webviewView.webview.onDidReceiveMessage(
      (message) => this._handleMessage(message),
      undefined,
      this.context.subscriptions
    );
  }

  private _handleMessage(message: { command: string }): void {
    const commandMap: Record<string, string> = {
      clean: 'pyclean.beautifyFile',
      lint: 'pyclean.checkFile',
      fix: 'pyclean.fixFile',
      doctor: 'pyclean.doctor',
      health: 'pyclean.health',
      report: 'pyclean.report',
      showOutput: 'pyclean.showOutput',
    };
    const cmd = commandMap[message?.command];
    if (cmd) {
      vscode.commands.executeCommand(cmd);
    }
  }

  private _html(webview: vscode.Webview): string {
    const nonce = _nonce();
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta http-equiv="Content-Security-Policy"
  content="default-src 'none';
           style-src 'unsafe-inline' ${webview.cspSource};
           script-src 'nonce-${nonce}';" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  :root {
    --gap: 6px;
    --radius: 6px;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    padding: 10px 12px 16px;
    color: var(--vscode-foreground);
    font-family: var(--vscode-font-family);
    font-size: var(--vscode-font-size);
    background: transparent;
  }

  /* ── Section headers ── */
  .section-label {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--vscode-descriptionForeground);
    margin: 14px 0 6px;
  }

  /* ── Health score ── */
  .health-card {
    background: var(--vscode-sideBar-background, var(--vscode-editor-background));
    border: 1px solid var(--vscode-panel-border);
    border-radius: var(--radius);
    padding: 10px 12px;
    margin-bottom: 4px;
  }
  .health-overall {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }
  .health-label { font-weight: 700; font-size: 12px; }
  .health-score {
    font-size: 20px;
    font-weight: 800;
    color: var(--vscode-charts-green);
  }
  .health-bar-track {
    width: 100%;
    height: 4px;
    background: var(--vscode-panel-border);
    border-radius: 2px;
    margin-bottom: 10px;
    overflow: hidden;
  }
  .health-bar-fill {
    height: 100%;
    background: var(--vscode-charts-green);
    border-radius: 2px;
    transition: width 0.4s ease;
  }
  .health-categories { display: flex; flex-direction: column; gap: 4px; }
  .health-row {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
  .health-cat-name {
    flex: 0 0 76px;
    color: var(--vscode-descriptionForeground);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .health-mini-bar-track {
    flex: 1;
    height: 3px;
    background: var(--vscode-panel-border);
    border-radius: 2px;
    overflow: hidden;
  }
  .health-mini-bar-fill {
    height: 100%;
    background: var(--vscode-charts-blue);
    border-radius: 2px;
  }
  .health-cat-score {
    flex: 0 0 26px;
    text-align: right;
    color: var(--vscode-descriptionForeground);
  }

  /* ── Buttons ── */
  .btn-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--gap);
  }
  button {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    width: 100%;
    padding: 7px 8px;
    border: 0;
    border-radius: var(--radius);
    cursor: pointer;
    font-size: 11px;
    font-weight: 600;
    font-family: inherit;
    color: var(--vscode-button-foreground);
    background: var(--vscode-button-background);
    transition: background 0.15s;
  }
  button:hover { background: var(--vscode-button-hoverBackground); }
  button.secondary {
    color: var(--vscode-foreground);
    background: var(--vscode-button-secondaryBackground);
  }
  button.secondary:hover { background: var(--vscode-button-secondaryHoverBackground); }
  button.wide { grid-column: 1 / -1; }

  /* ── Mode badge ── */
  .mode-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10px;
    color: var(--vscode-descriptionForeground);
    margin-top: 14px;
    opacity: 0.7;
  }
  .dot {
    width: 6px; height: 6px;
    border-radius: 50%;
    background: var(--vscode-charts-green);
    display: inline-block;
  }
  .dot.legacy { background: var(--vscode-charts-yellow); }
</style>
</head>
<body>

  <!-- Health Score -->
  <div class="section-label">Project Health</div>
  <div class="health-card">
    <div class="health-overall">
      <span class="health-label">Overall Score</span>
      <span class="health-score" id="scoreDisplay">—</span>
    </div>
    <div class="health-bar-track">
      <div class="health-bar-fill" id="scoreBar" style="width: 0%"></div>
    </div>
    <div class="health-categories" id="categories">
      <div class="health-row">
        <span class="health-cat-name">Formatting</span>
        <div class="health-mini-bar-track"><div class="health-mini-bar-fill" style="width:0%"></div></div>
        <span class="health-cat-score">—</span>
      </div>
      <div class="health-row">
        <span class="health-cat-name">Linting</span>
        <div class="health-mini-bar-track"><div class="health-mini-bar-fill" style="width:0%"></div></div>
        <span class="health-cat-score">—</span>
      </div>
    </div>
  </div>

  <!-- Quick Actions -->
  <div class="section-label">Quick Actions</div>
  <div class="btn-grid">
    <button data-command="clean">⚡ Clean</button>
    <button data-command="lint">🔍 Lint</button>
    <button data-command="fix">🔧 Fix</button>
    <button data-command="doctor">🩺 Doctor</button>
    <button class="secondary wide" data-command="report">📊 Full Report</button>
  </div>

  <!-- Analysis -->
  <div class="section-label">Analysis</div>
  <div class="btn-grid">
    <button class="secondary" data-command="health">🔬 Health Score</button>
    <button class="secondary" data-command="showOutput">📋 Output</button>
  </div>

  <!-- Mode badge -->
  <div class="mode-badge" id="modeBadge">
    <span class="dot legacy" id="modeDot"></span>
    <span id="modeText">Legacy mode</span>
  </div>

<script nonce="${nonce}">
  const vscode = acquireVsCodeApi();

  document.addEventListener('click', event => {
    const target = event.target?.closest('[data-command]');
    if (target) {
      vscode.postMessage({ command: target.dataset.command });
    }
  });

  // Fake initial health data (will be replaced by live data in v0.5)
  // For v0.3 we just show the UI skeleton
  const score = 0;
  document.getElementById('scoreDisplay').textContent = score > 0 ? score + '/100' : '—';
  document.getElementById('scoreBar').style.width = score + '%';
</script>
</body>
</html>`;
  }
}

function _nonce(): string {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  return Array.from({ length: 32 }, () => chars[Math.floor(Math.random() * chars.length)]).join('');
}
