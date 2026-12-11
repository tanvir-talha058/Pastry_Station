# Design direction

Professional, clean and minimal, with one exceptional thing: **the cake on screen is live.** It is
drawn in code (`static/js/cake.js`) and changes as the customer chooses. Icing pipes itself on, the
cake grows with the weight, round becomes square, the message is written in Bangla or English, and
dragging turns it. Everything around it stays quiet.

The clickable prototype is `wireframes/index.html`.

## Colour

| Token | Value | Use |
|---|---|---|
| `coconut` | `#fbfdfa` | Page ground |
| `pandan` | `#0e4b34` | Headings, selected choices, footer |
| `husk` | `#3b2418` | Body text |
| `icing` | `#c4185a` | The main action on a screen, and nothing else |
| `icing-dark` | `#9c0f45` | Hover, error text |
| `water` | `#dff1dc` | Default tint |

Each flavour has a flat tint that fills the area behind its cake. The tints are in `cake.js`.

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
| Choose a size or shape | The cake springs to its new size or outline |
| Price changes | The figure counts to the new price |
| Add to cart | The cake flies to the cart, and the count bounces |
| Move between screens | The cake carries over from one screen to the next |
| Order progresses | The timeline fills to the next step |

Under `prefers-reduced-motion` all of it is instant.

## Photography

Once real photos exist, shoot cakes from directly above on a plain ground, so photos and the drawn
cake line up. Use them in the catalogue and gallery. The customizer keeps the drawn cake.

## Rules

- Design at 375 px first. Nothing scrolls sideways except data tables.
- Touch targets are at least 44 px. Inputs are at least 16 px, so phones do not zoom.
- Labels are sentence case and say what happens: "Add to cart", not "Submit".
- Errors say what is missing and how to fix it.
- Text contrast is at least 4.5:1. Focus is always visible.
