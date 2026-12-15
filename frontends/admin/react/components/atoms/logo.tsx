import React, { FC, useMemo } from "react";

import "./logo.css";

interface LogoProps {
    height?: number;
    label?: string;
    style?: string[];
}

/**
 * The "budy" logotype, the name set in the bold sans serif of the
 * admin followed by a square dot in the brand mint, sized by its
 * height (as its font size) and colored by the text around it.
 */
export const Logo: FC<LogoProps> = ({
    height = 20,
    label = "Budy",
    style = []
}) => {
    const classes = useMemo(
        () => ["logo", ...style].filter(Boolean).join(" "),
        [style]
    );
    return (
        <span
            className={classes}
            style={{ fontSize: height }}
            role={label ? "img" : undefined}
            aria-label={label || undefined}
            aria-hidden={label ? undefined : true}
        >
            budy
            <span className="logo-dot" aria-hidden="true" />
        </span>
    );
};
