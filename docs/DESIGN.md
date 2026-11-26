# Design system

## Direction

SupportAI uses a restrained support-operations interface: warm neutral gray canvas, white work surfaces, slate text, and a focused indigo accent. The sidebar and top bar keep workspace navigation stable while each page presents a clear task hierarchy.

## Typography and color

DM Sans is used for interface text; Manrope is used for the brand and large metric values. The primary accent is `#4b68df`, text is `#182230`, muted copy is `#758092`, borders are `#e8ebf0`, and the canvas is `#f7f8fa`. Status colors use green for resolved, amber for high priority/waiting states, and red for escalations and critical priority.

## Layout and components

The shell combines a 232px navigation rail, workspace header, and centered content region. Shared patterns include metric cards, bordered panels, compact tables, status badges, filter controls, conversation bubbles, source cards, and action buttons.

## Responsive behavior

At widths below 1100px, ticket context is hidden and metric cards collapse to two columns. At widths below 720px, sidebar labels are hidden, page content tightens, analytics stack, and inbox columns become vertically arranged. Tables scroll horizontally.

## Interaction states

Buttons and rows expose hover states; selected tickets use an indigo-tinted surface. Empty filters show an explicit empty state. API errors are displayed as a retryable message; successful actions display a brief toast. Mock provider mode is visible in the global header.

## Known gaps

The current CSS is hand-authored and does not use Tailwind or shadcn. Google Fonts are requested remotely; system sans-serif fallbacks are provided. Accessibility can be improved with richer keyboard focus handling, ARIA labels, and dialog components.
