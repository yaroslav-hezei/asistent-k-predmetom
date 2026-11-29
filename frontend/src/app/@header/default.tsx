/**
 * The `header` slot: page-specific controls in the top bar (see app/layout.tsx), rendered on the server
 * with the page, so they do not pop in after hydration. Nothing on a full page load of other routes.
 */
export default function NoHeader() {
  return null;
}
