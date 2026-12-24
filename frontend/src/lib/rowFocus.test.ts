import { beforeEach, describe, expect, it, vi } from "vitest";
import { moveRowFocus, pressInRow } from "@/lib/rowFocus";

const focused = () => document.activeElement?.id;

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  document.body.innerHTML = `<main>
    <div id="a" data-row tabindex="-1"><button>Edit</button></div>
    <div id="b" data-row tabindex="-1"></div>
  </main>`;
});

describe("row focus", () => {
  it("starts on the first row and stops at the ends", () => {
    moveRowFocus(1);
    expect(focused()).toBe("a");
    moveRowFocus(1);
    moveRowFocus(1);
    expect(focused()).toBe("b");
    moveRowFocus(-1);
    moveRowFocus(-1);
    expect(focused()).toBe("a");
  });

  it("presses a control only in the focused row", () => {
    const clicked = vi.fn();
    document.querySelector("button")!.addEventListener("click", clicked);
    pressInRow("button");
    expect(clicked).not.toHaveBeenCalled();
    moveRowFocus(1);
    pressInRow("button");
    expect(clicked).toHaveBeenCalledOnce();
  });
});
