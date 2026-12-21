import { useEffect, useRef } from "react";

import { ScanDetector, scanValue } from "../utils/scan";

/**
 * Verifies if the target of a key is a field, in which case the key is
 * typed into it (e.g. a code typed by hand, or scanned into the field)
 * and is neither taken as part of a scan nor kept from the field, the
 * inputs with nothing to type (e.g. the checkbox of a pickup, focused
 * once it's selected) being no fields.
 */
const isField = (target: EventTarget | null): boolean => {
    if (target instanceof HTMLInputElement) {
        return !/^(checkbox|radio|button|submit|reset)$/.test(target.type);
    }
    return (
        target instanceof HTMLElement &&
        (target.isContentEditable ||
            /^(textarea|select)$/i.test(target.nodeName))
    );
};

/**
 * Listens to the scans of the barcode readers in the whole page, with
 * no field to be focused, calling the provided handler with the value
 * of every scan (e.g. the barcode of the tag of a parcel), the keys of
 * the scans being kept from the page (e.g. its buttons and shortcuts).
 */
export const useScan = (onScan: (value: string) => void): void => {
    const handler = useRef(onScan);
    handler.current = onScan;

    useEffect(() => {
        const detector = new ScanDetector();

        // the keys of a scan typed outside of a field are neither handled
        // by the page nor shown as focusing its element (e.g. a button
        // clicked before the scan, shown as focused once a key is pressed)
        const verify = (event: KeyboardEvent) => {
            if (!detector.isScanKey(event, Date.now())) return;
            const focused = document.activeElement;
            if (focused instanceof HTMLElement) focused.blur();
            event.stopPropagation();
            event.preventDefault();
        };
        const onKeyDown = (event: KeyboardEvent) => {
            if (isField(event.target)) return;
            verify(event);
            detector.keyDown(event, Date.now());
        };
        const onKeyUp = (event: KeyboardEvent) => {
            if (isField(event.target)) {
                detector.reset();
                return;
            }
            verify(event);
            const scan = detector.keyUp(event, Date.now());
            if (!scan) return;
            event.stopPropagation();
            event.preventDefault();
            handler.current(scanValue(scan));
        };
        document.addEventListener("keydown", onKeyDown, true);
        document.addEventListener("keyup", onKeyUp, true);
        return () => {
            document.removeEventListener("keydown", onKeyDown, true);
            document.removeEventListener("keyup", onKeyUp, true);
        };
    }, []);
};
