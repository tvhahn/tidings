/**
 * Single-key shortcuts: `"["`, `"?"`, or a pair pressed in turn, `"g j"`.
 *
 * One window listener serves every registration, so a page can bind keys while
 * it is mounted and nothing else has to know. When two bind the same key the
 * latest wins. Keys are ignored while typing, while a dialog or menu is open,
 * and when a modifier is held, so browser shortcuts are never taken over.
 */

type Handler = () => void;

/** How long the second key of a pair may take. */
const PAIR_WINDOW_MS = 1200;

const handlers = new Map<string, Handler[]>();
let lead = "";
let leadAt = 0;

const TYPING = "input:not([type=checkbox]):not([type=radio]), textarea, select, [contenteditable]";
const OVERLAY = "[role=dialog], [role=alertdialog], [role=menu], [role=listbox]";

function isBusy(target: EventTarget | null): boolean {
  if (target instanceof Element && target.closest(TYPING)) return true;
  return document.querySelector(OVERLAY) !== null;
}

function onKeyDown(event: KeyboardEvent) {
  if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) return;
  if (event.key === "Shift" || isBusy(event.target)) return;
  const key = event.key.toLowerCase();
  const pair = lead && event.timeStamp - leadAt < PAIR_WINDOW_MS ? `${lead} ${key}` : "";
  lead = "";
  const handler = handlers.get(pair)?.at(-1) ?? handlers.get(key)?.at(-1);
  if (handler) {
    event.preventDefault();
    handler();
    return;
  }
  if ([...handlers.keys()].some((combo) => combo.startsWith(`${key} `))) {
    lead = key;
    leadAt = event.timeStamp;
  }
}

/** Binds `keys` until the returned function is called. */
export function bindShortcut(keys: string, handler: Handler): () => void {
  if (handlers.size === 0) window.addEventListener("keydown", onKeyDown);
  handlers.set(keys, [...(handlers.get(keys) ?? []), handler]);
  return () => {
    const left = (handlers.get(keys) ?? []).filter((h) => h !== handler);
    if (left.length > 0) handlers.set(keys, left);
    else handlers.delete(keys);
    if (handlers.size === 0) window.removeEventListener("keydown", onKeyDown);
  };
}
