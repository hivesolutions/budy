import React, { FC, ReactNode } from "react";

import "./timeline.css";

export interface TimelineEvent {
    time: string;
    title: string;
    detail?: ReactNode;
    variant?: "default" | "success" | "error" | "warning" | "info";
}

interface TimelineProps {
    events: TimelineEvent[];
    emptyMessage?: string;
}

export const Timeline: FC<TimelineProps> = ({
    events,
    emptyMessage = "Nothing happened yet"
}) => {
    if (events.length === 0) {
        return <p className="timeline-empty">{emptyMessage}</p>;
    }
    return (
        <ol className="timeline">
            {events.map((event, index) => (
                <li key={index} className="timeline-step">
                    <span className="timeline-time">{event.time}</span>
                    <span
                        className={`timeline-dot timeline-dot-${event.variant ?? "default"}`}
                        aria-hidden="true"
                    />
                    <span className="timeline-text">
                        <span className="timeline-title">{event.title}</span>
                        {event.detail && (
                            <span className="timeline-detail">
                                {event.detail}
                            </span>
                        )}
                    </span>
                </li>
            ))}
        </ol>
    );
};
