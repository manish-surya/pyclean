/**
 * PyClean VS Code Extension — v0.3.0
 *
 * Architecture: thin shell over the PyClean Core Engine.
 *
 * The extension operates in two modes (auto-detected at startup):
 *   'native'  — delegates to `pyclean --json` (Core Engine installed)
 *   'legacy'  — calls Ruff/Black directly (v0.2.x fallback)
 *
 * All business logic lives in packages/core (Python).
 * This file only handles VS Code API integration.
 */

import * as vscode from 'vscode';
import { engineClient } from './engine/client';
import { formatPython, checkSyntaxOnly, checkPythonFull, ensureToolsAvailable } from './pythonTools';
import { getActivePythonEditor, getSelectedOrFullRange } from './utils';
import { showInteractivePreview } from './preview';
import { PyCleanSidebarProvider } from './ui/sidebar/SidebarProvider';
import { DashboardPanel } from './ui/dashboard/DashboardPanel';

const output = vscode.window.createOutputChannel('PyClean');
let statusBarItem: vscode.StatusBarItem;

export function activate(context: vscode.ExtensionContext): void {
  context.subscriptions.push(output);

  // Status bar
  statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  statusBarItem.text = '$(wand) PyClean';
  statusBarItem.tooltip = 'PyClean: Beautify current Python file';
  statusBarItem.command = 'pyclean.beautifyFile';
  context.subscriptions.push(statusBarItem);

  // Sidebar
  const sidebarProvider = new PyCleanSidebarProvider(context.extensionUri, context);
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(PyCleanSidebarProvider.viewType, sidebarProvider)
  );

  // Commands
  context.subscriptions.push(
    vscode.commands.registerCommand('pyclean.showOutput', () => output.show(true)),
    vscode.commands.registerCommand('pyclean.checkFile', () => checkCurrentFile()),
    vscode.commands.registerCommand('pyclean.beautifyFile', () => beautify(false, context)),
    vscode.commands.registerCommand('pyclean.beautifySelection', () => beautify(true, context)),
    // New v0.3 commands
    vscode.commands.registerCommand('pyclean.fixFile', () => fixCurrentFile()),
    vscode.commands.registerCommand('pyclean.doctor', () => runDoctor()),
    vscode.commands.registerCommand('pyclean.health', () => runHealth()),
    vscode.commands.registerCommand('pyclean.report', () => runReport()),
    // v0.5.0 — Dashboard
    vscode.commands.registerCommand('pyclean.openDashboard', () =>
      DashboardPanel.createOrShow(context.extensionUri)
    ),
  );

  // Listeners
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

  // Detect and log engine mode
  engineClient.getMode().then(mode => {
    output.appendLine(`PyClean v0.5.0 activated. Engine mode: ${mode}`);
    if (mode === 'legacy') {
      output.appendLine(
        'Tip: install the PyClean Python package for full features:\n  pip install pyclean'
      );
    }
  }).catch(() => {
    output.appendLine('PyClean activated (using legacy mode).');
  });
}

// ─── Status bar ──────────────────────────────────────────────────────────────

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

// ─── Commands ─────────────────────────────────────────────────────────────────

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
  output.appendLine(
    selectionOnly ? 'PyClean: beautifying selected code…' : 'PyClean: beautifying current Python file…'
  );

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
      const choice = await vscode.window.showInformationMessage(
        'Apply PyClean formatting?', 'Apply', 'Reject'
      );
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

async function fixCurrentFile(): Promise<void> {
  const editor = getActivePythonEditor();
  if (!editor) return;

  const mode = await engineClient.getMode();
  if (mode === 'legacy') {
    vscode.commands.executeCommand('pyclean.beautifyFile');
    return;
  }

  output.clear();
  output.appendLine('PyClean: auto-fixing lint issues…');
  const result = await engineClient.lintFile(editor.document.fileName);
  if (!result) {
    vscode.window.showWarningMessage('PyClean: fix requires the PyClean Python package. Run: pip install pyclean');
    return;
  }
  const fixed = result.diagnostics.filter(d => d.fix?.is_auto_fixable).length;
  vscode.window.showInformationMessage(`PyClean ✔ Fixed ${fixed} issue(s).`);
}

async function runDoctor(): Promise<void> {
  const mode = await engineClient.getMode();
  if (mode === 'legacy') {
    vscode.window.showInformationMessage(
      'PyClean Doctor requires the PyClean Python package.', 'Install'
    ).then(choice => {
      if (choice === 'Install') {
        const t = vscode.window.createTerminal('PyClean');
        t.show();
        t.sendText('pip install pyclean');
      }
    });
    return;
  }
  const t = vscode.window.createTerminal({ name: 'PyClean Doctor' });
  t.show();
  t.sendText('pyclean doctor');
}

async function runHealth(): Promise<void> {
  // Open the rich Dashboard panel (falls back gracefully for legacy mode)
  vscode.commands.executeCommand('pyclean.openDashboard');
}

async function runReport(): Promise<void> {
  const mode = await engineClient.getMode();
  if (mode === 'legacy') {
    vscode.window.showInformationMessage('PyClean Report requires the PyClean Python package. Run: pip install pyclean');
    return;
  }
  const t = vscode.window.createTerminal({ name: 'PyClean' });
  t.show();
  t.sendText('pyclean report');
}

function handleError(err: unknown): void {
  const msg = err instanceof Error ? err.message : String(err);
  output.appendLine(`\nERROR: ${msg}`);
  output.show(true);
  vscode.window.showErrorMessage(`PyClean: ${msg}`);
}

export function deactivate(): void {
  // Nothing to tear down.
}
