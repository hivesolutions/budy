/**
 * The sections of the admin, by the first segment of their
 * path, with their labels and the labels of their groups, as
 * shown in the breadcrumb.
 */
const SECTIONS = new Map<string, { label: string; group?: string }>([
    ["", { label: "Home" }],
    ["orders", { label: "Orders", group: "Store" }],
    ["pickups", { label: "Store pickups", group: "Store" }]
]);

export interface Breadcrumb {
    label: string;
    path: string | null;
}

/**
 * Decodes the (URI encoded) segment of a path, keeping it as
 * it is when it's not a valid encoding (e.g., a lone "%").
 */
const decodeSegment = (segment: string): string => {
    try {
        return decodeURIComponent(segment);
    } catch {
        return segment;
    }
};

/**
 * Builds the breadcrumb of the page with the provided path, the
 * group of its section (with no page of its own), the section and
 * the identifier of the shown item, if any (e.g., "/orders/12"
 * is "Store", "Orders" and "12"), the unknown paths being the
 * home, as they're redirected to it.
 */
export const getBreadcrumbs = (pathname: string): Breadcrumb[] => {
    const [section = "", id] = pathname.split("/").filter(Boolean);
    const info = SECTIONS.get(section);
    if (info === undefined) return [{ label: "Home", path: "/" }];
    const breadcrumbs: Breadcrumb[] = [];
    if (info.group) breadcrumbs.push({ label: info.group, path: null });
    breadcrumbs.push({ label: info.label, path: `/${section}` });
    if (id) {
        breadcrumbs.push({
            label: decodeSegment(id),
            path: `/${section}/${id}`
        });
    }
    return breadcrumbs;
};
