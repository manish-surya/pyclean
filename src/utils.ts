import * as vscode from 'vscode';

/**
 * Returns the active text editor if it contains a Python file.
 * Shows a user-friendly error message and returns undefined otherwise.
 */
export function getActivePythonEditor(): vscode.TextEditor | undefined {
  const editor = vscode.window.activeTextEditor;

  if (!editor) {
    vscode.window.showErrorMessage('PyClean: Open a Python file first.');
    return undefined;
  }

  if (editor.document.languageId !== 'python') {
    vscode.window.showErrorMessage(
      `PyClean: This command only works on Python files (current file type: ${editor.document.languageId}).`
    );
    return undefined;
  }

  return editor;
}

/**
 * Returns the current selection range, or the full document range if there
 * is no active selection or selectionOnly is false.
 */
export function getSelectedOrFullRange(
  editor:        vscode.TextEditor,
  selectionOnly: boolean
): vscode.Range {
  if (selectionOnly && !editor.selection.isEmpty) {
    return editor.selection;
  }

  const last = editor.document.lineCount - 1;
  const end  = editor.document.lineAt(last).range.end;
  return new vscode.Range(new vscode.Position(0, 0), end);
}
