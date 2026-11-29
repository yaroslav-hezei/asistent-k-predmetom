/**
 * Every route without its own top-bar controls. Needed for client-side navigation: without a match,
 * Next.js would keep showing the previous page's controls in the slot.
 */
export default function NoHeader() {
  return null;
}
