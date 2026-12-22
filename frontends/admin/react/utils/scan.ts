/**
 * The time (in milliseconds) allowed between the keys of a scan, as
 * the barcode readers type them (as a keyboard) much faster than a
 * person, the keys typed slower being discarded.
 */
export const LETTER_INTERVAL = 80;

/**
 * The ratio used to calculate the time allowed for a whole scan from
 * its length (in keys), multiplied by the interval of the keys.
 */
export const WORD_RATIO = 0.8;

/**
 * The time (in milliseconds) during which the keys after a key typed
 * too slowly for a scan are ignored, as typed by a person.
 */
export const SCAN_INTERVAL = 400;

/**
 * The minimum length of a sequence of keys for it to be a scan.
 */
export const MINIMUM_LENGTH = 6;

/**
 * The maximum time (in milliseconds) between the press and the release
 * of a key for it to be typed by a reader, as a person takes longer to
 * release a key (the readers release it right away).
 */
export const PRESS_INTERVAL = 20;

/**
 * The characters typed by the physical keys (codes), without and with
 * shift, in the US keyboard layout (the default one of the readers),
 * the letter keys being the letters of their codes (e.g. KeyA).
 */
export const US_LAYOUT: Record<string, [string, string]> = {
    Backquote: ["`", "~"],
    Digit1: ["1", "!"],
    Digit2: ["2", "@"],
    Digit3: ["3", "#"],
    Digit4: ["4", "$"],
    Digit5: ["5", "%"],
    Digit6: ["6", "^"],
    Digit7: ["7", "&"],
    Digit8: ["8", "*"],
    Digit9: ["9", "("],
    Digit0: ["0", ")"],
    Minus: ["-", "_"],
    Equal: ["=", "+"],
    BracketLeft: ["[", "{"],
    BracketRight: ["]", "}"],
    Backslash: ["\\", "|"],
    Semicolon: [";", ":"],
    Quote: ["'", '"'],
    Comma: [",", "<"],
    Period: [".", ">"],
    Slash: ["/", "?"],
    Space: [" ", " "]
};

/**
 * The key of a keyboard event, as used by the detection of the scans
 * (a subset of the keyboard event, so that it may be built in tests).
 */
export interface ScanKey {
    key?: string;
    code?: string;
    keyCode?: number;
    shiftKey?: boolean;
    repeat?: boolean;
}

/**
 * A scan detected from the keys, its value (in the US keyboard layout
 * of the readers) and the alternative one, as typed in the keyboard
 * layout of the system (for the readers with that layout).
 */
export interface Scan {
    value: string;
    alternative: string;
}

/**
 * Detects the scans of the barcode readers among the keys typed in the
 * page (as the readers type their scans as a keyboard), with no field
 * to be focused, after the scanning of UXF (used by Omni): the keys
 * typed fast enough, and released right after they're pressed, ending
 * with an enter, are a scan, the keys typed by a person being ignored.
 */
export class ScanDetector {
    sequence = "";
    typedSequence = "";
    previousTime: number | null = null;
    initialTime: number | null = null;
    ignoring = false;
    pressed = new Map<string, [string, string]>();
    pressTime: number | null = null;
    pressValue: number | null = null;

    /**
     * Registers the press of a key, keeping its characters (in the US
     * keyboard layout and as typed) for its release, as by then the
     * shift state may have changed (e.g. the readers press the shift of
     * the next character before releasing the key).
     */
    keyDown(event: ScanKey, time: number): void {
        const characters = this.characters(event);
        if (characters && event.code) this.pressed.set(event.code, characters);
        if (!event.repeat) {
            this.pressTime = time;
            this.pressValue = event.keyCode ?? null;
        }
    }

    /**
     * Registers the release of a key, returning the scan it ends (with
     * the enter key), if any.
     */
    keyUp(event: ScanKey, time: number): Scan | null {
        const keyCode = event.keyCode ?? 0;
        const delta = time - (this.previousTime ?? time);
        const initialTime = this.initialTime ?? time;

        // retrieves the characters of the key from its press, the one of
        // the US keyboard layout (the value) and the typed one (for the
        // readers with the keyboard layout of the system)
        let key =
            event.key === "Unidentified" || event.key === "Spacebar"
                ? undefined
                : event.key;
        const characters = event.code ? this.pressed.get(event.code) : null;
        if (characters && event.code) this.pressed.delete(event.code);
        const typed = characters ? characters[1] : key;
        key = characters ? characters[0] : key;

        // the keys that type no character (e.g. the shift of the readers
        // for the shifted characters) are not part of the sequence
        if ((key && key.length > 1 && keyCode !== 13) || keyCode === 16) {
            return null;
        }

        // the keys right after a key typed too slowly are ignored, as
        // typed by a person, until the interval between scans passes
        if (this.ignoring) {
            if (delta < SCAN_INTERVAL) {
                this.previousTime = time;
                return null;
            }
            this.ignoring = false;
        }

        let sequence = this.sequence;
        let typedSequence = this.typedSequence;
        let initial = initialTime;
        if (delta > LETTER_INTERVAL) {
            if (delta < SCAN_INTERVAL) {
                this.reset();
                this.previousTime = time;
                this.ignoring = true;
                return null;
            }
            sequence = "";
            typedSequence = "";
            initial = time;
        }

        // the enter key ends the sequence, that is a scan when it's long
        // enough and typed fast enough as a whole
        if (keyCode === 13) {
            const valid =
                sequence.length >= MINIMUM_LENGTH &&
                time - initial < sequence.length * WORD_RATIO * LETTER_INTERVAL;
            this.reset();
            if (!valid) return null;

            // a typed sequence of digits (e.g. of a reader with a layout
            // with shifted digits, as the French one) is the value, the
            // one of the US layout being its alternative
            const digits =
                /^\d+$/.test(typedSequence) && !/^\d+$/.test(sequence);
            return {
                value: digits ? typedSequence : sequence,
                alternative: digits ? sequence : typedSequence
            };
        }

        const character =
            key && key.length === 1 ? key : String.fromCharCode(keyCode);
        this.sequence = sequence + character;
        this.typedSequence =
            typedSequence + (typed && typed.length === 1 ? typed : character);
        this.previousTime = time;
        this.initialTime = initial;
        return null;
    }

    /**
     * Verifies if the key is part of a scan, released right after the
     * previous one or right after its press (as only the readers do), so
     * that it's kept from the page (e.g. its shortcuts or its buttons).
     */
    isScanKey(event: ScanKey & { type?: string }, time: number): boolean {
        const pressTime =
            event.type === "keyup" &&
            this.pressValue === (event.keyCode ?? null)
                ? this.pressTime
                : null;
        return Boolean(
            (this.previousTime !== null &&
                time - this.previousTime < LETTER_INTERVAL) ||
            (pressTime !== null && time - pressTime < PRESS_INTERVAL)
        );
    }

    characters(event: ScanKey): [string, string] | null {
        const code = event.code ?? "";
        const characters: [string, string] | undefined = /^Key[A-Z]$/.test(code)
            ? [code.charAt(3).toLowerCase(), code.charAt(3)]
            : US_LAYOUT[code];
        if (!characters) return null;
        return [characters[event.shiftKey ? 1 : 0], event.key ?? ""];
    }

    reset(): void {
        this.sequence = "";
        this.typedSequence = "";
        this.previousTime = null;
        this.initialTime = null;
        this.ignoring = false;
    }
}

/**
 * The regular expression of the QR codes printed in the documents by
 * the AT rules (e.g. a transport slip), starting with their mandatory
 * fields in order, from the tax number of the issuer (A) to the ATCUD
 * of the document (H).
 */
export const QR_CODE_REGEX =
    /^A:[^*]*\*B:[^*]*\*C:[^*]*\*D:[^*]*\*E:[^*]*\*F:[^*]*\*G:[^*]*\*H:/;

/**
 * Picks the value of a scan to be resolved, the alternative one when it
 * is the QR code of a document and the value is not (e.g. a reader with
 * the keyboard layout of the system instead of the US one).
 */
export const scanValue = (scan: Scan): string =>
    !QR_CODE_REGEX.test(scan.value) && QR_CODE_REGEX.test(scan.alternative)
        ? scan.alternative
        : scan.value;
