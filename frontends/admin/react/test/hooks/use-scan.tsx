import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { cleanup, fireEvent, renderHook } from "@testing-library/react";

import { useScan } from "../../hooks";

const NOW = 1_000_000;

describe("UseScanTest", () => {
    let time = NOW;

    /**
     * Presses and releases a key at the current time, the release
     * being right after the press, as the readers type, returning
     * the events, so that their handling may be verified.
     */
    const press = (
        target: Element | Document,
        key: string,
        code: string,
        keyCode: number,
        hold = 2
    ) => {
        // the readers press the shift for the upper case letters, as
        // typed in the US layout by its physical keys
        const shiftKey = key.length === 1 && key !== key.toLowerCase();
        vi.setSystemTime(time);
        const down = new KeyboardEvent("keydown", {
            key: key,
            code: code,
            keyCode: keyCode,
            shiftKey: shiftKey,
            bubbles: true,
            cancelable: true
        });
        target.dispatchEvent(down);
        vi.setSystemTime(time + hold);
        const up = new KeyboardEvent("keyup", {
            key: key,
            code: code,
            keyCode: keyCode,
            shiftKey: shiftKey,
            bubbles: true,
            cancelable: true
        });
        target.dispatchEvent(up);
        return [down, up];
    };

    const type = (
        target: Element | Document,
        text: string,
        interval = 10,
        hold = 2
    ) => {
        const events: KeyboardEvent[] = [];
        for (const character of text) {
            const code = /\d/.test(character)
                ? `Digit${character}`
                : character === "-"
                  ? "Minus"
                  : `Key${character.toUpperCase()}`;
            events.push(
                ...press(
                    target,
                    character,
                    code,
                    character.toUpperCase().charCodeAt(0),
                    hold
                )
            );
            time += interval;
        }
        events.push(...press(target, "Enter", "Enter", 13, hold));
        return events;
    };

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        time = NOW;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
        document.body.innerHTML = "";
    });

    test("test_use_scan", () => {
        const onScan = vi.fn();
        renderHook(() => useScan(onScan));

        // the keys of the scan are kept from the page, as its handlers
        // (e.g. a button with the focus) would take them as their own
        const button = document.createElement("button");
        document.body.appendChild(button);
        button.focus();
        const events = type(document.body, "BD-000001");
        expect(onScan).toHaveBeenCalledTimes(1);
        expect(onScan).toHaveBeenCalledWith("BD-000001");
        expect(events.slice(1).every((event) => event.defaultPrevented)).toBe(
            true
        );
        expect(document.activeElement).toBe(document.body);
    });

    test("test_use_scan_typed", () => {
        // the keys typed by a person (slower and held longer than the
        // ones of a reader) are not a scan, and are left to the page
        const onScan = vi.fn();
        renderHook(() => useScan(onScan));
        const events = type(document.body, "BD-000001", 150, 60);
        expect(onScan).not.toHaveBeenCalled();
        expect(events.some((event) => event.defaultPrevented)).toBe(false);
    });

    test("test_use_scan_field", () => {
        // the keys typed into a field are the ones of the field, even
        // when typed as fast as a reader (e.g. a code scanned into it)
        const onScan = vi.fn();
        renderHook(() => useScan(onScan));
        const input = document.createElement("input");
        document.body.appendChild(input);
        const events = type(input, "123456");
        expect(onScan).not.toHaveBeenCalled();
        expect(events.some((event) => event.defaultPrevented)).toBe(false);

        // and the keys typed into a field are not the start of a scan
        // typed out of it, that would otherwise be long enough
        for (const character of "TRF") {
            press(input, character, `Key${character}`, character.charCodeAt(0));
            time += 10;
        }
        type(document.body, "00001");
        expect(onScan).not.toHaveBeenCalled();
        type(document.body, "TRF00001");
        expect(onScan).toHaveBeenCalledWith("TRF00001");
    });

    test("test_use_scan_checkbox", () => {
        // the inputs with nothing to type (e.g. the checkbox of a pickup,
        // focused once it's selected) don't keep the scan from the page
        const onScan = vi.fn();
        renderHook(() => useScan(onScan));
        const input = document.createElement("input");
        input.type = "checkbox";
        document.body.appendChild(input);
        input.focus();
        type(input, "TRF00001");
        expect(onScan).toHaveBeenCalledWith("TRF00001");
        expect(input.checked).toBe(false);

        // while the other fields keep the keys typed into them
        for (const name of ["textarea", "select"]) {
            const field = document.createElement(name);
            document.body.appendChild(field);
            type(field, "TRF00002");
        }
        expect(onScan).toHaveBeenCalledTimes(1);
    });

    test("test_use_scan_handler", () => {
        // the handler of the last render is the one called, as the
        // components that use the hook create a new one each time
        const first = vi.fn();
        const second = vi.fn();
        const { rerender } = renderHook(({ onScan }) => useScan(onScan), {
            initialProps: { onScan: first }
        });
        rerender({ onScan: second });
        type(document, "TRF00001");
        expect(first).not.toHaveBeenCalled();
        expect(second).toHaveBeenCalledWith("TRF00001");
    });

    test("test_use_scan_unmount", () => {
        const onScan = vi.fn();
        const { unmount } = renderHook(() => useScan(onScan));
        unmount();
        type(document.body, "TRF00001");
        expect(onScan).not.toHaveBeenCalled();
        fireEvent.keyUp(document.body, { key: "Enter", keyCode: 13 });
        expect(onScan).not.toHaveBeenCalled();
    });
});
