import { afterEach, describe, expect, it, vi } from "vitest";
import { bindShortcut } from "@/lib/shortcuts";

const off: (() => void)[] = [];
function bind(keys: string) {
  const handler = vi.fn();
  off.push(bindShortcut(keys, handler));
  return handler;
}
function press(key: string, init: KeyboardEventInit = {}, target: EventTarget = document.body) {
  target.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, ...init }));
}

afterEach(() => {
  off.splice(0).forEach((unbind) => unbind());
  document.body.innerHTML = "";
});

describe("bindShortcut", () => {
  it("runs a single key and a pair pressed in turn", () => {
    const next = bind("]");
    const journal = bind("g j");
    press("]");
    press("g");
    press("j");
    expect(next).toHaveBeenCalledOnce();
    expect(journal).toHaveBeenCalledOnce();
  });

  it("prefers the pair, then goes back to the single key", () => {
    const down = bind("j");
    const journal = bind("g j");
    press("g");
    press("j");
    expect(down).not.toHaveBeenCalled();
    press("j");
    expect(down).toHaveBeenCalledOnce();
    expect(journal).toHaveBeenCalledOnce();
  });

  it("stays out of the way of typing, open dialogs and browser shortcuts", () => {
    const category = bind("c");
    document.body.innerHTML = "<input /><input type='checkbox' />";
    press("c", {}, document.querySelector("input")!);
    press("c", { metaKey: true });
    expect(category).not.toHaveBeenCalled();
    press("c", {}, document.querySelector("[type=checkbox]")!);
    expect(category).toHaveBeenCalledOnce();
    document.body.innerHTML = "<div role='dialog'></div>";
    press("c");
    expect(category).toHaveBeenCalledOnce();
  });

  it("lets the latest binding win and restores the earlier one", () => {
    const first = bind("[");
    const second = vi.fn();
    const unbind = bindShortcut("[", second);
    press("[");
    unbind();
    press("[");
    expect(second).toHaveBeenCalledOnce();
    expect(first).toHaveBeenCalledOnce();
  });
});
