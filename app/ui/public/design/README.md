A calm, neutral system for product interfaces: one dark brand color, generous targets, and a clear answer for every state.

## Principles

- One `primary` action per view. Everything else is `secondary` or `ghost`.
- Every screen that loads data handles loading, error, empty and ready. Use `AsyncView`.
- Say what happened and what to do next, in plain words.
- No decoration that costs speed: no gradients, no entrance animations, shadows only on dialogs and toasts.

## Content

Sentence case everywhere. Buttons start with a verb: "Create project", "Save changes". Speak to the reader as "you". Errors name the fix: "Enter a project name." No emoji.

## Color

- Page `bg`, containers `surface`, text `text`, secondary text `text-muted`.
- `obs-dark` is the brand dark. In light it is `primary`; in dark it becomes `surface`, and `primary` turns light.
- `accent` is for focus rings and informational messages, not for decoration.
- `success`, `warning` and `danger` always come with a word or icon.
- Inputs and secondary buttons are edged with `border-strong`; `border` is decoration only.

## Type

System font (`font-sans`): nothing to download, and it covers Hebrew and Latin on current devices. Styles: `display`, `title`, `heading`, `body`, `body-sm`, `label`, `caption`. Inputs stay at 1rem so phones do not zoom.

## Shape and spacing

`buttons-radius` (13px) on buttons and nav items, `radius-sm` on inputs, `radius-lg` on cards and dialogs. Spacing runs on `space-1` to `space-7`; keep at least `space-3` between buttons.

## Buttons and states

| state | treatment |
| --- | --- |
| hover | darker or tinted fill; secondary also gets a `text` edge |
| active | pressed fill and 1px nudge |
| focus | 3px solid `accent` ring, 2px offset |
| disabled | `disabled-bg` and `disabled-text`, not-allowed cursor |
| busy | spinner over the label, width unchanged, repeat presses ignored |

Targets are at least `control-height` (44px).

## Responsive

Layouts wrap and use `obs-grid` for card lists. At 640px and below the navigation folds into a menu; at 480px and below dialog buttons stack full width.

## Accessibility

Native elements first (button, input, select, dialog). Visible labels on every field. Status changes are announced. Motion is reduced when the reader asks for it. Layout uses logical properties, so right-to-left works by setting `dir="rtl"`.

## Errors

Wrap each independent region in `ErrorBoundary`. It catches render errors only; pass `onError` to `Button` for failed actions and show an `Alert`.

## Iconography

Six simple line icons are built into the bundle (check, alert, info, close, menu, inbox), 2px stroke, drawn in the current text color. There is no logo: set the product name in type.

## Using it

Load `tokens.css`, `components/bundle.css`, React 18 and ReactDOM (in `components/lib/`), then `components/bundle.js`; components are on `window.Obs`. Set `data-theme="dark"` on the root element for dark. `components/ExampleScreen/preview.html` shows them working together.
