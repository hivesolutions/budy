import React, { ReactNode } from "react";

import { Card, Loader } from "../atoms";

import "./data-table.css";

interface Column<T> {
    key: string;
    header: string;
    render: (item: T) => ReactNode;
    align?: "left" | "right";
}

interface DataTableProps<T> {
    columns: Column<T>[];
    data: T[];
    loading?: boolean;
    emptyMessage?: string;
    header?: ReactNode;
    footer?: ReactNode;
    onRowClick?: (item: T) => void;
}

/**
 * Builds the class of the cells of a column, the right aligned
 * ones (e.g. of amounts) having their own class.
 */
const cellClass = <T,>(col: Column<T>): string | undefined =>
    col.align === "right" ? "data-table-right" : undefined;

/**
 * The controls that handle their own clicks inside a row, whose
 * clicks don't also click the row (e.g. a link to the same page,
 * that would then be opened twice).
 */
const CONTROLS = "a, button, input, select, textarea, label";

export function DataTable<T>({
    columns,
    data,
    loading = false,
    emptyMessage = "No data available",
    header,
    footer,
    onRowClick
}: DataTableProps<T>) {
    return (
        <Card style={["data-table-card"]}>
            {header}
            {loading ? (
                <div className="data-table-loading">
                    <Loader />
                </div>
            ) : (
                <div className="data-table-scroll">
                    <table className="data-table">
                        <thead>
                            <tr>
                                {columns.map((col) => (
                                    <th
                                        key={col.key}
                                        className={cellClass(col)}
                                    >
                                        {col.header}
                                    </th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {data.length === 0 ? (
                                <tr>
                                    <td
                                        colSpan={columns.length}
                                        className="data-table-empty"
                                    >
                                        {emptyMessage}
                                    </td>
                                </tr>
                            ) : (
                                data.map((item, index) => (
                                    <tr
                                        key={index}
                                        className={
                                            onRowClick
                                                ? "data-table-row-clickable"
                                                : undefined
                                        }
                                        onClick={
                                            onRowClick
                                                ? (event) => {
                                                      const target =
                                                          event.target as HTMLElement;
                                                      if (
                                                          target.closest(
                                                              CONTROLS
                                                          )
                                                      )
                                                          return;
                                                      onRowClick(item);
                                                  }
                                                : undefined
                                        }
                                    >
                                        {columns.map((col) => (
                                            <td
                                                key={col.key}
                                                className={cellClass(col)}
                                                data-label={col.header}
                                            >
                                                {col.render(item)}
                                            </td>
                                        ))}
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            )}
            {footer && !loading && (
                <div className="data-table-footer">{footer}</div>
            )}
        </Card>
    );
}
