import * as vscode from 'vscode';
import { formatPython, checkSyntaxOnly, checkPythonFull, ensureToolsAvailable } from './pythonTools';
import { getActivePythonEditor, getSelectedOrFullRange } from './utils';
import { showInteractivePreview } from './preview';

const output = vscode.window.createOutputChannel('PyClean');
let statusBarItem: vscode.StatusBarItem;

export function activate(context: vscode.ExtensionContext): void {
  context.subscriptions.push(output);

  statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  statusBarItem.text = '$(wand) PyClean';
  statusBarItem.tooltip = 'PyClean: Beautify current Python file';
  statusBarItem.command = 'pyclean.beautifyFile';
  context.subscriptions.push(statusBarItem);

  const sidebarProvider = new PyCleanSidebarProvider(context.extensionUri);
  context.subscriptions.push(vscode.window.registerWebviewViewProvider('pycleanSidebar', sidebarProvider));

  context.subscriptions.push(
    vscode.commands.registerCommand('pyclean.showOutput', () => output.show(true)),
    vscode.commands.registerCommand('pyclean.checkFile', () => checkCurrentFile()),
    vscode.commands.registerCommand('pyclean.beautifyFile', () => beautify(false, context)),
    vscode.commands.registerCommand('pyclean.beautifySelection', () => beautify(true, context))
  );

  context.subscriptions.push(
    vscode.window.onDidChangeActiveTextEditor(updateStatusBar),
    vscode.workspace.onDidOpenTextDocument(updateStatusBarFromDocument),
    vscode.workspace.onDidCloseTextDocument(updateStatusBarFromDocument),
    vscode.workspace.onDidChangeConfiguration(event => {
      if (event.affectsConfiguration('pyclean.showStatusBarButton')) {
        updateStatusBar(vscode.window.activeTextEditor);
      }
    })
  );

  updateStatusBar(vscode.window.activeTextEditor);
  output.appendLine('PyClean activated. Use the top-right editor button, PyClean sidebar, status-bar button, context menu, or Command Palette.');
}

function updateStatusBar(editor: vscode.TextEditor | undefined): void {
  const show = vscode.workspace.getConfiguration('pyclean').get<boolean>('showStatusBarButton', true);
  if (show && editor?.document.languageId === 'python') {
    statusBarItem.show();
  } else {
    statusBarItem.hide();
  }
}

function updateStatusBarFromDocument(): void {
  updateStatusBar(vscode.window.activeTextEditor);
}

async function checkCurrentFile(): Promise<void> {
  const editor = getActivePythonEditor();
  if (!editor) return;

  output.clear();
  output.appendLine('PyClean: running full syntax + lint check…');

  try {
    await ensureToolsAvailable(output);
    const result = await checkPythonFull(editor.document.getText(), output);

    if (result.ok) {
      vscode.window.showInformationMessage('PyClean ✔ No syntax errors or lint issues found.');
    } else {
      output.show(true);
      vscode.window.showWarningMessage('PyClean: issues found — see Output panel for details.');
    }
  } catch (err) {
    handleError(err);
  }
}

async function beautify(selectionOnly: boolean, context: vscode.ExtensionContext): Promise<void> {
  const editor = getActivePythonEditor();
  if (!editor) return;

  const cfg = vscode.workspace.getConfiguration('pyclean');
  const showDiff = cfg.get<boolean>('showDiffBeforeApply', true);
  const range = getSelectedOrFullRange(editor, selectionOnly);
  const original = editor.document.getText(range);

  if (!original.trim()) {
    vscode.window.showWarningMessage('PyClean: Nothing to format.');
    return;
  }

  output.clear();
  output.appendLine(selectionOnly ? 'PyClean: beautifying selected code…' : 'PyClean: beautifying current Python file…');

  try {
    await ensureToolsAvailable(output);

    const syntax = await checkSyntaxOnly(original, output);
    if (!syntax.ok) {
      output.show(true);
      vscode.window.showErrorMessage('PyClean: syntax errors found — fix them first. Nothing was changed.');
      return;
    }

    const formatted = await formatPython(original, output);

    if (formatted === original) {
      vscode.window.showInformationMessage('PyClean ✔ Code is already clean — nothing to do.');
      return;
    }

    let finalCode = formatted;
    let targetEditor = editor;

    if (showDiff) {
      const preview = await showInteractivePreview(
        selectionOnly ? 'Selection' : editor.document.fileName,
        original,
        formatted,
        selectionOnly,
        editor,
        context
      );

      if (!preview.applied || preview.code === undefined) {
        vscode.window.showInformationMessage('PyClean: changes rejected.');
        return;
      }

      finalCode = preview.code;
      targetEditor = preview.editor ?? editor;
    } else {
      const choice = await vscode.window.showInformationMessage('Apply PyClean formatting?', 'Apply', 'Reject');
      if (choice !== 'Apply') {
        vscode.window.showInformationMessage('PyClean: changes rejected.');
        return;
      }
    }

    if (finalCode === original) {
      vscode.window.showInformationMessage('PyClean: all changes were rejected. File unchanged.');
      return;
    }

    const applied = await targetEditor.edit(editBuilder => {
      editBuilder.replace(range, finalCode);
    });

    if (!applied) {
      throw new Error('VS Code refused to apply the edit. Try saving the file and running PyClean again.');
    }

    vscode.window.showInformationMessage('PyClean ✔ Changes applied successfully.');
  } catch (err) {
    handleError(err);
  }
}

function handleError(err: unknown): void {
  const msg = err instanceof Error ? err.message : String(err);
  output.appendLine(`\nERROR: ${msg}`);
  output.show(true);
  vscode.window.showErrorMessage(`PyClean: ${msg}`);
}

class PyCleanSidebarProvider implements vscode.WebviewViewProvider {
  constructor(private readonly extensionUri: vscode.Uri) {}

  resolveWebviewView(webviewView: vscode.WebviewView): void {
    webviewView.webview.options = { enableScripts: true };
    webviewView.webview.html = this.html(webviewView.webview);
    webviewView.webview.onDidReceiveMessage(message => {
      switch (message?.command) {
        case 'beautifyFile':
          vscode.commands.executeCommand('pyclean.beautifyFile');
          break;
        case 'beautifySelection':
          vscode.commands.executeCommand('pyclean.beautifySelection');
          break;
        case 'checkFile':
          vscode.commands.executeCommand('pyclean.checkFile');
          break;
        case 'showOutput':
          vscode.commands.executeCommand('pyclean.showOutput');
          break;
      }
    });
  }

  private html(webview: vscode.Webview): string {
    const nonce = getNonce();
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' ${webview.cspSource}; script-src 'nonce-${nonce}';" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  body { padding: 12px; color: var(--vscode-foreground); font-family: var(--vscode-font-family); }
  h2 { font-size: 14px; margin: 0 0 8px; }
  p { color: var(--vscode-descriptionForeground); font-size: 12px; line-height: 1.45; }
  button { width: 100%; margin: 6px 0; padding: 8px 10px; border: 0; border-radius: 6px; cursor: pointer; color: var(--vscode-button-foreground); background: var(--vscode-button-background); font-weight: 600; }
  button:hover { background: var(--vscode-button-hoverBackground); }
  .secondary { color: var(--vscode-foreground); background: var(--vscode-button-secondaryBackground); }
  .secondary:hover { background: var(--vscode-button-secondaryHoverBackground); }
</style>
</head>
<body>
  <h2>PyClean</h2>
  <p>Python-only local formatter using Ruff + Black. No code leaves your machine.</p>
  <button data-command="beautifyFile">$(wand) Beautify Current File</button>
  <button data-command="beautifySelection">Beautify Selection</button>
  <button class="secondary" data-command="checkFile">Check Syntax + Lint</button>
  <button class="secondary" data-command="showOutput">Show Output</button>
  <script nonce="${nonce}">
    const vscode = acquireVsCodeApi();
    document.addEventListener('click', event => {
      const target = event.target;
      if (target instanceof HTMLElement && target.dataset.command) {
        vscode.postMessage({ command: target.dataset.command });
      }
    });
  </script>
</body>
</html>`;
  }
}

function getNonce(): string {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  let value = '';
  for (let i = 0; i < 32; i++) value += chars.charAt(Math.floor(Math.random() * chars.length));
  return value;
}

export function deactivate(): void {
  // Nothing to tear down.
}
