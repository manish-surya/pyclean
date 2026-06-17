import * as vscode from 'vscode';

interface DiffBlock {
  id: number;
  before: string[];
  after: string[];
  beforeStart: number;
  beforeEnd: number;
}

interface Suggestion {
  title: string;
  detail: string;
  severity: 'info' | 'warning';
}

interface PreviewResult {
  applied: boolean;
  code?: string;
  editor?: vscode.TextEditor;
}

interface PreviewSession {
  id: string;
  panel: vscode.WebviewPanel;
  sourceName: string;
  title: string;
  before: string;
  after: string;
  beforeLines: string[];
  blocks: DiffBlock[];
  suggestions: Suggestion[];
  choices: Map<number, 'accepted' | 'rejected'>;
  originEditor: vscode.TextEditor;
  resolve: (result: PreviewResult) => void;
  settled: boolean;
}

const sessions = new Map<string, PreviewSession>();
let commandsRegistered = false;

export async function showInteractivePreview(
  sourceName: string,
  before: string,
  after: string,
  selectionOnly: boolean,
  originEditor: vscode.TextEditor,
  context: vscode.ExtensionContext
): Promise<PreviewResult> {
  registerPreviewCommands(context);

  const title = selectionOnly ? 'PyClean Preview: Selection' : `PyClean Preview: ${basename(sourceName)}`;
  const panel = vscode.window.createWebviewPanel('pycleanPreview', title, vscode.ViewColumn.Beside, {
    enableScripts: false,
    enableCommandUris: true,
    retainContextWhenHidden: true,
  });

  const beforeLines = splitLines(before);
  const blocks = buildChangeBlocks(beforeLines, splitLines(after));
  const suggestions = buildSuggestions(after);
  const sessionId = makeSessionId();

  return new Promise(resolve => {
    const session: PreviewSession = {
      id: sessionId,
      panel,
      sourceName,
      title,
      before,
      after,
      beforeLines,
      blocks,
      suggestions,
      choices: new Map(blocks.map(block => [block.id, 'accepted'])),
      originEditor,
      resolve,
      settled: false,
    };

    sessions.set(sessionId, session);
    renderSession(session);

    panel.onDidDispose(
      () => {
        const active = sessions.get(sessionId);
        if (active && !active.settled) {
          active.settled = true;
          sessions.delete(sessionId);
          active.resolve({ applied: false });
        }
      },
      undefined,
      context.subscriptions
    );
  });
}

function registerPreviewCommands(context: vscode.ExtensionContext): void {
  if (commandsRegistered) return;
  commandsRegistered = true;

  context.subscriptions.push(
    vscode.commands.registerCommand('pyclean.previewAction', async (payload: unknown) => {
      const actionPayload = normalizePayload(payload);
      if (!actionPayload) return;

      const session = sessions.get(actionPayload.sessionId);
      if (!session || session.settled) return;

      switch (actionPayload.action) {
        case 'acceptBlock':
          if (typeof actionPayload.blockId === 'number') {
            session.choices.set(actionPayload.blockId, 'accepted');
            renderSession(session);
          }
          break;
        case 'rejectBlock':
          if (typeof actionPayload.blockId === 'number') {
            session.choices.set(actionPayload.blockId, 'rejected');
            renderSession(session);
          }
          break;
        case 'acceptAll':
          await finishSession(session, { applied: true, code: session.after });
          break;
        case 'rejectAll':
          await finishSession(session, { applied: false });
          break;
        case 'applyCurrent':
          await finishSession(session, { applied: true, code: buildFinalCode(session) });
          break;
      }
    })
  );
}

function normalizePayload(payload: unknown): { sessionId: string; action: string; blockId?: number } | undefined {
  if (!payload || typeof payload !== 'object') return undefined;
  const data = payload as Record<string, unknown>;
  if (typeof data.sessionId !== 'string' || typeof data.action !== 'string') return undefined;
  const blockId = typeof data.blockId === 'number' ? data.blockId : undefined;
  return { sessionId: data.sessionId, action: data.action, blockId };
}

async function finishSession(session: PreviewSession, result: PreviewResult): Promise<void> {
  if (session.settled) return;
  session.settled = true;
  sessions.delete(session.id);
  session.panel.dispose();

  if (result.applied) {
    const reopened = await vscode.window.showTextDocument(session.originEditor.document, {
      preview: false,
      preserveFocus: false,
    });
    session.resolve({ ...result, editor: reopened });
    return;
  }

  session.resolve(result);
}

function renderSession(session: PreviewSession): void {
  session.panel.webview.html = buildHtml(session);
}

function commandUri(session: PreviewSession, action: string, blockId?: number): string {
  const args = [{ sessionId: session.id, action, ...(typeof blockId === 'number' ? { blockId } : {}) }];
  return `command:pyclean.previewAction?${encodeURIComponent(JSON.stringify(args))}`;
}

function buildFinalCode(session: PreviewSession): string {
  let cursor = 0;
  const finalLines: string[] = [];

  for (const block of session.blocks) {
    while (cursor < block.beforeStart) {
      finalLines.push(session.beforeLines[cursor++]);
    }

    const replacement = session.choices.get(block.id) === 'accepted' ? block.after : block.before;
    finalLines.push(...replacement);
    cursor = block.beforeEnd;
  }

  while (cursor < session.beforeLines.length) {
    finalLines.push(session.beforeLines[cursor++]);
  }

  return finalLines.join('\n');
}

function buildChangeBlocks(beforeLines: string[], afterLines: string[]): DiffBlock[] {
  const ops = buildOpcodes(beforeLines, afterLines);
  const blocks: DiffBlock[] = [];

  for (const op of ops) {
    if (op.kind === 'equal') continue;
    blocks.push({
      id: blocks.length,
      before: beforeLines.slice(op.aStart, op.aEnd),
      after: afterLines.slice(op.bStart, op.bEnd),
      beforeStart: op.aStart,
      beforeEnd: op.aEnd,
    });
  }

  return blocks;
}

function buildOpcodes(a: string[], b: string[]): Array<{ kind: 'equal' | 'replace'; aStart: number; aEnd: number; bStart: number; bEnd: number }> {
  const m = a.length;
  const n = b.length;
  const dp: number[][] = Array.from({ length: m + 1 }, () => Array(n + 1).fill(0));

  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const matches: Array<[number, number]> = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      matches.push([i, j]);
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      i++;
    } else {
      j++;
    }
  }

  const ops: Array<{ kind: 'equal' | 'replace'; aStart: number; aEnd: number; bStart: number; bEnd: number }> = [];
  let aCursor = 0;
  let bCursor = 0;

  for (const [aMatch, bMatch] of matches) {
    if (aCursor < aMatch || bCursor < bMatch) {
      ops.push({ kind: 'replace', aStart: aCursor, aEnd: aMatch, bStart: bCursor, bEnd: bMatch });
    }
    ops.push({ kind: 'equal', aStart: aMatch, aEnd: aMatch + 1, bStart: bMatch, bEnd: bMatch + 1 });
    aCursor = aMatch + 1;
    bCursor = bMatch + 1;
  }

  if (aCursor < m || bCursor < n) {
    ops.push({ kind: 'replace', aStart: aCursor, aEnd: m, bStart: bCursor, bEnd: n });
  }

  return mergeNearbyReplacementBlocks(ops);
}

function mergeNearbyReplacementBlocks(
  ops: Array<{ kind: 'equal' | 'replace'; aStart: number; aEnd: number; bStart: number; bEnd: number }>
): Array<{ kind: 'equal' | 'replace'; aStart: number; aEnd: number; bStart: number; bEnd: number }> {
  const result: Array<{ kind: 'equal' | 'replace'; aStart: number; aEnd: number; bStart: number; bEnd: number }> = [];

  for (let i = 0; i < ops.length; i++) {
    const current = ops[i];
    const previous = result[result.length - 1];
    const next = ops[i + 1];

    // Formatting often changes a line, keeps one small equal separator, then changes the next line.
    // Merge across very small equal islands so each red/green pair stays semantically aligned.
    if (
      current.kind === 'equal' &&
      current.aEnd - current.aStart <= 1 &&
      previous?.kind === 'replace' &&
      next?.kind === 'replace'
    ) {
      previous.aEnd = next.aEnd;
      previous.bEnd = next.bEnd;
      i++;
      continue;
    }

    result.push({ ...current });
  }

  return result;
}

function splitLines(text: string): string[] {
  if (text.length === 0) return [];
  return text.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n');
}

function buildSuggestions(code: string): Suggestion[] {
  const suggestions: Suggestion[] = [];
  const lines = splitLines(code);
  const seen = new Set<string>();

  const add = (title: string, detail: string, severity: Suggestion['severity'] = 'info') => {
    const key = `${title}:${detail}`;
    if (!seen.has(key)) {
      seen.add(key);
      suggestions.push({ title, detail, severity });
    }
  };

  for (const line of lines) {
    const variable = line.match(/^\s*([a-zA-Z_]\w*)\s*=/);
    if (variable && /^[a-z]$/.test(variable[1]) && !['i', 'j', 'k', 'x', 'y', 'z'].includes(variable[1])) {
      add('Improve variable naming', `Variable "${variable[1]}" is very short. Prefer a name that describes its meaning.`);
    }

    const fn = line.match(/^\s*def\s+([a-zA-Z_]\w*)\s*\(/);
    if (fn && /^(foo|bar|test|data|func|my_function)$/.test(fn[1])) {
      add('Use intention-revealing function names', `Function "${fn[1]}" may be too generic. Use a name that describes the behavior.`);
    }

    const cls = line.match(/^\s*class\s+([a-zA-Z_]\w*)/);
    if (cls && !/^[A-Z][A-Za-z0-9]+$/.test(cls[1])) {
      add('Use PascalCase for class names', `Class "${cls[1]}" should usually be named like "StudentRecord" or "DataLoader".`, 'warning');
    }

    if (/except\s*:/.test(line)) {
      add('Avoid bare except clauses', 'Catch specific exceptions instead of using bare `except:`.', 'warning');
    }

    if (/open\(.+\)/.test(line) && !/with\s+open\(/.test(line)) {
      add('Use context managers for files', 'Prefer `with open(...) as file:` so files are closed safely.', 'warning');
    }

    if (/print\(/.test(line)) {
      add('Consider logging for real applications', 'For production code, prefer the `logging` module instead of many `print(...)` calls.');
    }
  }

  if (lines.length > 120) {
    add('Consider splitting the file', 'This file is getting long. Split unrelated responsibilities into smaller modules.');
  }

  return suggestions.slice(0, 8);
}

function buildHtml(session: PreviewSession): string {
  const cspSource = session.panel.webview.cspSource;
  const suggestionsHtml = renderSuggestionsHtml(session.suggestions);
  const blocksHtml = renderBlocksHtml(session);
  const accepted = [...session.choices.values()].filter(value => value === 'accepted').length;
  const summaryText = session.blocks.length === 0
    ? 'No changed blocks were found.'
    : `${accepted} of ${session.blocks.length} changed blocks currently accepted.`;

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${cspSource} https:; style-src 'unsafe-inline' ${cspSource};" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>${escapeHtml(session.title)}</title>
<style>
  :root {
    --bg: var(--vscode-editor-background);
    --fg: var(--vscode-editor-foreground);
    --border: var(--vscode-panel-border);
    --muted: var(--vscode-descriptionForeground);
    --button: var(--vscode-button-background);
    --button-fg: var(--vscode-button-foreground);
    --button-hover: var(--vscode-button-hoverBackground);
    --danger: #d73a49;
    --danger-bg: rgba(215, 58, 73, 0.13);
    --ok: #238636;
    --ok-bg: rgba(35, 134, 54, 0.14);
    --warn-bg: rgba(255, 196, 0, 0.14);
  }
  * { box-sizing: border-box; }
  body { margin: 0; color: var(--fg); background: var(--bg); font-family: var(--vscode-font-family); }
  header { position: sticky; top: 0; z-index: 10; display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 10px 12px; border-bottom: 1px solid var(--border); background: var(--bg); }
  h1 { font-size: 13px; margin: 0; font-weight: 700; }
  .subtitle { color: var(--muted); font-size: 11px; margin-top: 3px; max-width: 520px; line-height: 1.35; }
  .toolbar { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
  a.button { display: inline-flex; align-items: center; justify-content: center; text-decoration: none; border: 1px solid transparent; border-radius: 5px; padding: 5px 8px; cursor: pointer; color: var(--button-fg); background: var(--button); font-size: 11px; font-weight: 700; line-height: 1.1; min-height: 26px; }
  a.button:hover { background: var(--button-hover); }
  a.accept { background: var(--ok); color: white; }
  a.reject { background: var(--danger); color: white; }
  a.secondary { color: var(--fg); background: var(--vscode-button-secondaryBackground); }
  .container { padding: 12px; }
  .summary { margin-bottom: 10px; color: var(--muted); font-size: 12px; }
  .suggestions { border: 1px solid var(--border); border-radius: 7px; padding: 10px; margin-bottom: 12px; background: var(--vscode-sideBar-background); }
  .suggestions h2 { margin: 0 0 8px; font-size: 12px; }
  .suggestions ul { margin: 0; padding-left: 18px; }
  .suggestions li { margin: 6px 0; font-size: 12px; line-height: 1.4; }
  .suggestions .warning { background: var(--warn-bg); border-radius: 4px; padding: 2px 4px; }
  .block { border: 1px solid var(--border); border-radius: 7px; margin-bottom: 12px; overflow: hidden; }
  .blockHeader { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 7px 9px; border-bottom: 1px solid var(--border); background: var(--vscode-sideBar-background); }
  .blockTitle { font-weight: 700; font-size: 12px; }
  .blockActions { display: flex; gap: 6px; }
  .split { display: grid; grid-template-columns: 1fr 1fr; min-height: 70px; }
  .pane:first-child { border-right: 1px solid var(--border); }
  .paneTitle { padding: 6px 9px; border-bottom: 1px solid var(--border); color: var(--muted); font-size: 11px; }
  pre { margin: 0; padding: 9px; overflow: auto; font-family: var(--vscode-editor-font-family), monospace; font-size: var(--vscode-editor-font-size); line-height: 1.45; white-space: pre-wrap; }
  .before pre { background: var(--danger-bg); }
  .after pre { background: var(--ok-bg); }
  .state { color: var(--muted); font-size: 11px; }
  .accepted .state { color: var(--ok); }
  .rejected .state { color: var(--danger); }
  .rejected .after pre { opacity: 0.42; }
  .accepted .before pre { opacity: 0.62; }
  .empty { color: var(--muted); font-style: italic; }
  @media (max-width: 900px) { .split { grid-template-columns: 1fr; } .pane:first-child { border-right: none; border-bottom: 1px solid var(--border); } }
</style>
</head>
<body>
  <header>
    <div>
      <h1>${escapeHtml(session.title)}</h1>
      <div class="subtitle">Review each matched change block. Red is the original block; green is only the corresponding corrected block.</div>
    </div>
    <div class="toolbar">
      <a class="button accept" href="${commandUri(session, 'acceptAll')}">✓ Accept File</a>
      <a class="button reject" href="${commandUri(session, 'rejectAll')}">✕ Reject File</a>
      <a class="button" href="${commandUri(session, 'applyCurrent')}">Apply Choices</a>
    </div>
  </header>
  <div class="container">
    <div class="summary">${escapeHtml(summaryText)}</div>
    <section class="suggestions">${suggestionsHtml}</section>
    <div>${blocksHtml}</div>
  </div>
</body>
</html>`;
}

function renderSuggestionsHtml(suggestions: Suggestion[]): string {
  if (!suggestions.length) {
    return '<h2>Suggestions</h2><p class="empty">No extra readability suggestions found. Formatting-only changes are ready to review.</p>';
  }

  return '<h2>Suggestions</h2><ul>' + suggestions.map(s =>
    `<li class="${escapeHtml(s.severity)}"><strong>${escapeHtml(s.title)}:</strong> ${escapeHtml(s.detail)}</li>`
  ).join('') + '</ul>';
}

function renderBlocksHtml(session: PreviewSession): string {
  if (!session.blocks.length) {
    return '<p class="empty">The formatted code is identical to the original.</p>';
  }

  return session.blocks.map(block => {
    const state = session.choices.get(block.id) ?? 'accepted';
    const beforeHtml = escapeHtml(block.before.join('\n')) || '<span class="empty">No previous lines</span>';
    const afterHtml = escapeHtml(block.after.join('\n')) || '<span class="empty">No corrected lines</span>';
    return `<section class="block ${state}" data-block-id="${block.id}">
      <div class="blockHeader">
        <div>
          <div class="blockTitle">Change block ${block.id + 1}</div>
          <div class="state">${state === 'accepted' ? 'Accepted' : 'Rejected'}</div>
        </div>
        <div class="blockActions">
          <a class="button accept" href="${commandUri(session, 'acceptBlock', block.id)}">✓ Accept</a>
          <a class="button reject" href="${commandUri(session, 'rejectBlock', block.id)}">✕ Reject</a>
        </div>
      </div>
      <div class="split">
        <div class="pane before">
          <div class="paneTitle">Previous code</div>
          <pre>${beforeHtml}</pre>
        </div>
        <div class="pane after">
          <div class="paneTitle">Corrected code</div>
          <pre>${afterHtml}</pre>
        </div>
      </div>
    </section>`;
  }).join('');
}

function basename(value: string): string {
  return value.split(/[\\/]/).pop() || value;
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function makeSessionId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}
