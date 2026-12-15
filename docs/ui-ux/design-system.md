# UI/UX design system notes

## Brand tokens (`apps/web/tailwind.config.ts`)

| Token | Value | Use |
| --- | --- | --- |
| `ink` | `#102D27` | primary surfaces, sidebar, dark cards |
| `lime` | `#C9F45D` | accent, primary actions in dark contexts |
| `mist` | `#F2F5F3` | app background |
| `surface` | `#FFFFFF` | cards |
| `cobalt` | `#3267E3` | secondary analytics colour |
| `muted` | `#52665C` | secondary text |
| `line` | `#DCE5DF` | hairline borders |
| `ok / warn / danger` | `#287C5C / #8A5909 / #A13C38` | semantic states |

## Typography

- **Manrope** (`font-display`) for editorial headings — tight tracking, large sizes.
- **Inter** (`font-body`) for interface text.
- **Noto Sans Bengali** (`font-assamese`) for Assamese labels (verified glyph rendering).
- Tabular numerals (`tabular-nums`) everywhere statistics appear.

## Layout language

- Command: dark fixed sidebar (collapsible → icon rail at <1000px), top bar with
  notifications, generous page padding, max width 1600px.
- Field/Farm: 520px-centred mobile shell, sticky bottom tab navigation, 44px+ touch targets.
- Public: editorial landing with contour-map motif, hero headline clamp(44–92px),
  card grid, dark contrast band.

## Component library (`components/ui.tsx`)

`Logo, Eyebrow, Card, Metric, Button, LinkButton, Chip, StatusChip, Bar, Table/Td,
EmptyState, ErrorState, Loading, Field, Note, PageHead` — every screen composes these so
states (loading/empty/error) stay consistent.

## Application states checklist

Every major screen implements: loading (spinner + label), empty (title + body + action),
error (alert role + retry), offline (banner + queued sync), permission-denied (redirect to
the correct workspace), and success confirmations for consequential actions. Confirmation
dialogs guard destructive flows (verification rejection requires a documented reason).

## Accessibility practice

- WCAG 2.1 AA-oriented contrast on ink/lime combinations.
- Full keyboard navigation; strong `focus-visible` outlines (cobalt, offset).
- `aria-current` navigation, `role="alert"`/`role="status"` live regions, labelled forms,
  progressbar roles on completion bars.
- `prefers-reduced-motion` disables all animation globally.
- Charts include text alternatives and the underlying tables remain available.

## Avoided (per design direction)

Purple gradients, glassmorphism, glow effects, generic admin clutter, decorative 3D,
large interruptive animations, AI-slop patterns. Photographs are never presented as specific
Assam locations — the public site uses an original vector map illustration instead.
