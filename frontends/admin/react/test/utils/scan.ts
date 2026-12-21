import { beforeEach, describe, expect, test } from "vitest";

import {
    LETTER_INTERVAL,
    MINIMUM_LENGTH,
    QR_CODE_REGEX,
    SCAN_INTERVAL,
    ScanDetector,
    ScanKey,
    US_LAYOUT,
    scanValue
} from "../../utils/scan";

/**
 * The physical key (code) and the shift state that type a character
 * in the US keyboard layout, as the readers press them.
 */
const keyOf = (character: string): ScanKey => {
    if (/^[a-z]$/i.test(character)) {
        return {
            code: `Key${character.toUpperCase()}`,
            keyCode: character.toUpperCase().charCodeAt(0),
            shiftKey: character !== character.toLowerCase()
        };
    }
    const [code, characters] = Object.entries(US_LAYOUT).find(
        ([, characters]) => characters.includes(character)
    ) as [string, [string, string]];
    return {
        code: code,
        keyCode: character.charCodeAt(0),
        shiftKey: characters[1] === character && characters[0] !== character
    };
};

/**
 * Types the provided characters (and an enter) as a reader does, each
 * key released right after its press and the keys typed one after the
 * other at the provided interval, the system typing the provided keys
 * (its keyboard layout) or the ones of the US layout by default.
 */
const type = (
    detector: ScanDetector,
    text: string,
    start = 1000,
    interval = 10,
    typed?: string
) => {
    let time = start;
    let scan = null;
    for (const [index, character] of Array.from(text).entries()) {
        const key = {
            ...keyOf(character),
            key: typed ? typed[index] : character
        };
        detector.keyDown(key, time);
        scan = detector.keyUp(key, time + 2);
        time += interval;
    }
    const enter = { code: "Enter", key: "Enter", keyCode: 13 };
    detector.keyDown(enter, time);
    scan = detector.keyUp(enter, time + 2);
    return scan;
};

describe("ScanTest", () => {
    let detector: ScanDetector;

    beforeEach(() => {
        detector = new ScanDetector();
    });

    test("test_key_down", () => {
        // the characters of the key are kept from its press, as the
        // shift may be released before the key is (e.g. by a reader)
        detector.keyDown({ code: "Digit8", key: "*", shiftKey: true }, 1000);
        expect(detector.pressed.get("Digit8")).toEqual(["*", "*"]);
        expect(detector.pressTime).toBe(1000);

        // a key that types no character (e.g. the shift) is not kept,
        // and the repetitions of a key are not new presses
        detector.keyDown(
            { code: "ShiftLeft", key: "Shift", keyCode: 16 },
            1010
        );
        expect(detector.pressed.has("ShiftLeft")).toBe(false);
        expect(detector.pressValue).toBe(16);
        detector.keyDown({ code: "KeyA", key: "a", repeat: true }, 1020);
        expect(detector.pressTime).toBe(1010);
    });

    test("test_key_up", () => {
        expect(type(detector, "TRF00001")).toEqual({
            value: "TRF00001",
            alternative: "TRF00001"
        });
        expect(type(detector, "BD-000001", 5000)).toEqual({
            value: "BD-000001",
            alternative: "BD-000001"
        });

        // the detector is reset after every scan, for the next one
        expect(detector.sequence).toBe("");
        expect(detector.previousTime).toBe(null);
    });

    test("test_key_up_shift", () => {
        // the shifted characters of the reader keep their shift from
        // the press, its own key not being part of the sequence
        const shift = { code: "ShiftLeft", key: "Shift", keyCode: 16 };
        let time = 1000;
        for (const character of "A:1*B:2") {
            const key = { ...keyOf(character), key: character };
            if (key.shiftKey) detector.keyDown(shift, time);
            detector.keyDown(key, time + 1);
            if (key.shiftKey) detector.keyUp(shift, time + 2);
            detector.keyUp({ ...key, shiftKey: false }, time + 3);
            time += 10;
        }
        const enter = { code: "Enter", key: "Enter", keyCode: 13 };
        expect(detector.keyUp(enter, time)).toEqual({
            value: "A:1*B:2",
            alternative: "A:1*B:2"
        });
    });

    test("test_key_up_layout", () => {
        // a reader with the French layout types the digits shifted, as
        // read in the US layout, the digits typed being the value
        expect(type(detector, "!@#$%^", 1000, 10, "123456")).toEqual({
            value: "123456",
            alternative: "!@#$%^"
        });

        // while the US layout is the value of the other sequences, with
        // the characters typed in the system layout as the alternative
        expect(type(detector, "123456", 5000, 10, "&é\"'(-")).toEqual({
            value: "123456",
            alternative: "&é\"'(-"
        });
    });

    test("test_key_up_unidentified", () => {
        // a key with no known code or character is typed by its code
        let time = 1000;
        for (const keyCode of [66, 68, 45, 48, 48, 49]) {
            detector.keyUp({ key: "Unidentified", keyCode: keyCode }, time);
            time += 10;
        }
        expect(detector.keyUp({ key: "Enter", keyCode: 13 }, time)?.value).toBe(
            "BD-001"
        );
    });

    test("test_key_up_short", () => {
        // the sequences shorter than a barcode are typed by a person
        expect(type(detector, "BD-01")).toBe(null);
        expect(MINIMUM_LENGTH).toBe(6);
    });

    test("test_key_up_slow", () => {
        // the keys typed slower than a reader are typed by a person, as
        // the ones right after them, until a pause between the scans
        expect(type(detector, "TRF00001", 1000, LETTER_INTERVAL + 20)).toBe(
            null
        );
        expect(detector.ignoring).toBe(true);
        expect(type(detector, "TRF00001", 1802 + SCAN_INTERVAL)).toEqual({
            value: "TRF00001",
            alternative: "TRF00001"
        });

        // a pause shorter than the one between scans keeps ignoring
        type(detector, "TR", 3000, LETTER_INTERVAL + 20);
        expect(type(detector, "TRF00001", 3200 + SCAN_INTERVAL / 2)).toBe(null);
    });

    test("test_key_up_word", () => {
        // every key typed fast enough is not enough, as the whole word
        // must be typed within the time of its length
        expect(type(detector, "TRF00001", 1000, LETTER_INTERVAL - 5)).toBe(
            null
        );
    });

    test("test_key_up_pause", () => {
        // a sequence after a pause starts a new scan, the keys typed
        // before the pause being left out of it
        type(detector, "XYZ", 1000);
        expect(detector.sequence).toBe("");
        detector.keyUp({ ...keyOf("Q"), key: "Q" }, 2000);
        expect(type(detector, "TRF00001", 2000 + SCAN_INTERVAL)).toEqual({
            value: "TRF00001",
            alternative: "TRF00001"
        });
    });

    test("test_is_scan_key", () => {
        // the keys right after the previous one of a sequence and the
        // keys released right after their press are part of a scan
        expect(detector.isScanKey({ keyCode: 65 }, 1000)).toBe(false);
        detector.keyUp({ ...keyOf("A"), key: "A" }, 1000);
        expect(detector.isScanKey({ keyCode: 66 }, 1010)).toBe(true);
        expect(
            detector.isScanKey({ keyCode: 66 }, 1000 + LETTER_INTERVAL)
        ).toBe(false);

        detector.reset();
        detector.keyDown({ ...keyOf("A"), key: "A" }, 2000);
        expect(detector.isScanKey({ type: "keyup", keyCode: 65 }, 2005)).toBe(
            true
        );
        expect(detector.isScanKey({ type: "keyup", keyCode: 65 }, 2100)).toBe(
            false
        );
        expect(detector.isScanKey({ type: "keyup", keyCode: 66 }, 2005)).toBe(
            false
        );
        expect(detector.isScanKey({ type: "keydown", keyCode: 65 }, 2005)).toBe(
            false
        );
    });

    test("test_characters", () => {
        expect(detector.characters({ code: "KeyA", key: "q" })).toEqual([
            "a",
            "q"
        ]);
        expect(
            detector.characters({ code: "KeyA", key: "Q", shiftKey: true })
        ).toEqual(["A", "Q"]);
        expect(
            detector.characters({ code: "Digit8", key: "!", shiftKey: true })
        ).toEqual(["*", "!"]);
        expect(detector.characters({ code: "Semicolon" })).toEqual([";", ""]);
        expect(detector.characters({ code: "ShiftLeft" })).toBe(null);
        expect(detector.characters({ code: "Keya" })).toBe(null);
        expect(detector.characters({})).toBe(null);
    });

    test("test_reset", () => {
        detector.keyUp({ ...keyOf("A"), key: "A" }, 1000);
        expect(detector.sequence).toBe("A");
        detector.reset();
        expect(detector.sequence).toBe("");
        expect(detector.typedSequence).toBe("");
        expect(detector.previousTime).toBe(null);
        expect(detector.initialTime).toBe(null);

        // the keys ignored after the ones typed by a person are no longer
        // ignored, so that the scan right after the reset is detected
        type(detector, "TR", 2000, LETTER_INTERVAL + 20);
        expect(detector.ignoring).toBe(true);
        detector.reset();
        expect(type(detector, "TRF00001", 9000)).toEqual({
            value: "TRF00001",
            alternative: "TRF00001"
        });
    });

    test("test_scan_value", () => {
        const qrCode =
            "A:123456789*B:999999990*C:PT*D:GT*E:N*F:20261215*G:GT 1/1*H:ABCD1234-1*I1:0";
        expect(QR_CODE_REGEX.test(qrCode)).toBe(true);
        expect(QR_CODE_REGEX.test("A:1*B:2*H:3")).toBe(false);

        // the QR code of a document is the value, even when typed by a
        // reader with the layout of the system (as the alternative)
        expect(scanValue({ value: "TRF00001", alternative: "TRF00001" })).toBe(
            "TRF00001"
        );
        expect(scanValue({ value: "Q>&é", alternative: qrCode })).toBe(qrCode);
        expect(scanValue({ value: qrCode, alternative: "Q>&é" })).toBe(qrCode);
    });
});
