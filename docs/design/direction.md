# Design direction

Professional and quiet, with one exceptional thing: **a 3D cake that answers the customer**
(`static/js/cake3d.js`). They turn it, cut it, and see their message written on it. Each flavour floods
the screen with its own colour, with its name set huge behind the cake. The flood colours are the
`[data-look]` rules in `assets/css/source.css`.

`static/img/cakes` holds pictures of the same cakes, used for thumbnails, while the 3D loads, and where
WebGL is missing. After changing how cakes look, save new ones with `photograph()` in `cake3d.js`.

## Colour

| Token | Value | Use |
|---|---|---|
| `coconut` | `#fafbf8` | Page ground |
| `pandan` | `#2f5d50` | Headings, selected choices, footer |
| `husk` | `#40382f` | Body text |
| `icing` | `#b24c6b` | The main action on a screen, and nothing else |
| `icing-dark` | `#933a57` | Hover, error text |
| `water` | `#e8f1ea` | Default tint |


## Type

- **Baloo Da 2** (600, 700) for headings, prices and cake messages.
- **Hind Siliguri** (400, 500, 600) for everything else.

Both families draw Latin and Bangla, so the two languages look like one brand. Bangla gets more line
height because vowel signs sit above and below the line.

## Motion

Motion answers what the customer did. Nothing moves merely because the page scrolled.

| Moment | Animation |
|---|---|
| Choose a flavour | Icing pipes on dab by dab, and the tint cross-fades |
| Choose a slice | A slice comes out of the cake |
| Write a message | The cake tips forward to show it |
| Price changes | The figure counts to the new price |
| Move between screens | The cake carries over from one screen to the next |

Under `prefers-reduced-motion` all of it is instant.

## Photography

Design photos are uploaded in the admin and replace the 3D cake once chosen. Square photos, shot from
directly above on a plain ground, look best.

## Rules

- Design at 375 px first. Nothing scrolls sideways except data tables.
- Touch targets are at least 44 px. Inputs are at least 16 px, so phones do not zoom.
- Labels are sentence case and say what happens: "Add to cart", not "Submit".
- Errors say what is missing and how to fix it.
- Text contrast is at least 4.5:1. Focus is always visible.
