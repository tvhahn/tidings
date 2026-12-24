/**
 * Moving through transaction rows with the keyboard. A row opts in with
 * `data-row` and `tabIndex={-1}`; focus itself is the cursor, so the row's own
 * focus handlers and the browser's scroll-into-view do the rest.
 */

function currentRow(): HTMLElement | null {
  return document.activeElement?.closest<HTMLElement>("[data-row]") ?? null;
}

/** Focuses the next (`1`) or previous (`-1`) row; the first on screen if none has focus. */
export function moveRowFocus(step: 1 | -1): void {
  const rows = [...document.querySelectorAll<HTMLElement>("main [data-row]")];
  const from = currentRow();
  const next = from
    ? rows[rows.indexOf(from) + step]
    : rows.find((row) => row.getBoundingClientRect().top >= 0);
  if (!next) return;
  next.focus({ preventScroll: true });
  next.scrollIntoView({ block: "nearest" });
}

/** Presses a control inside the focused row, if that row has it. */
export function pressInRow(selector: string): void {
  currentRow()?.querySelector<HTMLElement>(selector)?.click();
}
