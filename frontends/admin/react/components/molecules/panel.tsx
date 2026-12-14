import React, { FC, ReactNode } from "react";

import { Card, Icon, Title } from "../atoms";

import "./panel.css";

interface PanelHeaderProps {
    title: string;
    description?: ReactNode;
    icon?: string;
    actions?: ReactNode;
}

interface PanelProps extends PanelHeaderProps {
    children?: ReactNode;
    style?: string[];
}

export const PanelHeader: FC<PanelHeaderProps> = ({
    title,
    description,
    icon,
    actions
}) => {
    return (
        <div className="panel-header">
            <div className="panel-heading">
                <Title level={3} style={["panel-title"]}>
                    {icon && <Icon icon={icon} size="sm" />}
                    {title}
                </Title>
                {description && (
                    <span className="panel-description">{description}</span>
                )}
            </div>
            {actions && <div className="panel-actions">{actions}</div>}
        </div>
    );
};

export const Panel: FC<PanelProps> = ({
    title,
    description,
    icon,
    actions,
    children,
    style = []
}) => {
    return (
        <Card style={["panel", ...style]}>
            <PanelHeader
                title={title}
                description={description}
                icon={icon}
                actions={actions}
            />
            {children}
        </Card>
    );
};
