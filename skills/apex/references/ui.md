# UI

A UI is done only when you have looked at it render and judged it as a designer would. Passing tests is not enough.

## Direction first

Before writing any CSS, fix a direction in one line: audience, mood, palette and type. For example: "calm, editorial, light-first; one ink accent; serif display over a system sans".

- **Derive it from what exists.** Match the product's or the repo's design system before inventing. For a page that fronts several products, take the palette they share.
- **Be specific, not generic.** Avoid the default AI look: an Inter-everything font, purple gradients, timid evenly spread colour, decorative gradient washes and identical cards. Choose a distinctive display face for headings and a quiet face for body text.
- **Colour.** Use one dominant base, one sharp accent and a neutral ramp. Define them as CSS variables, and give light and dark themes the same roles.
- **Atmosphere.** Create depth with one deliberate background treatment that serves the direction, rather than borders and shadows everywhere.
- **Variants.** For a new screen or a redesign, build 2–3 variants that differ in structure (layout, hierarchy, primary action), never in colour only. Build them inside the real host page with real data, screenshot each one, pick or merge, and delete the rest.
- **Restraint.** Keep one clear hierarchy per screen and a consistent spacing and type scale (e.g. 4/8 px steps; a modular type ratio).

## Layout and composition

- **Grids.** Use CSS grid with real breakpoints. A featured item may span two columns, and the rest fill the row exactly; check the row count at every width.
- **Cards.** Give cards the same structure with varied emphasis: media, eyebrow (a category label), title, tagline, body, tags, actions. Make the body flex so the actions sit at the bottom. Equal-height rows are fine: put the extra height into the body, never into a stretched image.
- **Media boxes.** Use a fixed aspect ratio, `object-fit: cover`, and explicit `width` and `height`. Never let an image grow to fill leftover space, because it crops the subject.
- **Overlays.** Never put content on top of the subject of an image. Put thumbnails, badges and controls beside or below it.
- **Hit targets.** Make a whole-card link either the one real link or a decorative overlay (`aria-hidden`, `tabindex=-1`) on top of a single real "Open" link. Never give one destination two announced links.

## Imagery

- **Real screenshots first.** Prefer real screenshots of the product to illustrations. Crop every image to one ratio (16:10 is a safe default), centred on its subject. Check each crop at its display size.
- **Weight.** Resize to twice the largest display size and use WebP (or a high-quality JPEG). Strip metadata. Set a total byte budget and report it.
- **Loading.** Load the first image above the fold eagerly with `fetchpriority="high"`, and lazy-load the rest. Before full-page screenshots, set every `img[loading=lazy]` to `eager` (or scroll through the page), then await `decode()` on every image; otherwise lazy images capture blank or never settle.
- **Missing assets.** Give an item without art a deterministic generated fallback in the palette, so a new item never looks broken.

## Copy

- **Facts only.** Use only facts from the source (README, repo description, product). Write no claims you cannot point to.
- **Grammar and repetition.** Taglines must be grammatical, short and different from the description underneath; do not echo the first words.
- **Line length.** The hero is one idea in at most two lines, and the sub-line fits one or two lines at desktop width; widen its max-width before shortening the meaning.

## Scale and states

- **Collections at scale.** Test any collection with 1, 2 and many items, plus a fixture of fake items with long, unicode and colliding names.
- **Empty state.** It says what to do next.
- **Filters.** Show them only when they would divide the list. Without JS, everything stays visible.
- **States to render.** Loading, error, one item, many items, very long text, unbreakable strings, missing fields and a slow network each render sensibly.

## Accessibility (WCAG 2.2 AA)

- **Structure.** Semantic landmarks and elements first, and a skip link.
- **Keyboard and labels.** Every control can be reached and operated by keyboard, with a visible focus ring of at least 3:1. Inputs and icon buttons have labels.
- **Contrast.** Text contrast is at least 4.5:1 (3:1 for large text and UI parts). axe cannot judge text on gradients, so compute those ratios by hand.
- **Not colour alone.** Colour is never the only signal. A selected chip also gets a check mark, border or weight, plus `aria-pressed` or `aria-current`.
- **Targets and motion.** Touch targets are at least 24 px (44 px preferred). Honour `prefers-reduced-motion`.

## Motion, stability and performance

- **Motion.** Animate only for feedback, continuity or orientation. Transitions take 150–300 ms, ease out on enter and in on exit, use `transform` and `opacity` only, and can be interrupted. Keyboard-repeated and high-frequency actions stay still. One staggered entrance beats many scattered effects.
- **Stability.** Reserve space for images, fonts and async content, so nothing shifts and controls stay where the user is about to click.
- **Performance.** Interactions run at 60 fps, input triggers no long tasks, and heavy below-the-fold content loads lazily.
- **Mobile.** Respect safe-area insets. Use inputs of at least 16 px so the page does not zoom, and sticky elements that survive the virtual keyboard.

## Static sites and hosting

- **No outside dependencies.** No external fonts, CDNs or analytics; bundle every asset. Set a CSP with no `unsafe-inline`, and put per-item colours in generated CSS.
- **Shared origins.** A root site (e.g. `user.github.io`) shares an origin with its sub-apps. Give it no service worker and no manifest whose scope covers them.

## The oracle: look, critique, fix

1. **Serve it.** Serve the build and capture screenshots at about 360, 1024 and 1440 px, in light and dark when both exist, plus no-JS, keyboard focus, error and empty pages, and a many-items fixture. Use Playwright or the host's browser.
2. **Look at every screenshot yourself.** Critique it as a designer would: hierarchy, crops, gaps, wrapping, repetition, clutter, balance between neighbouring cards, and anything that looks generic.
3. **Check the page.** Run axe at phone and desktop widths and expect zero serious or critical issues. Read the console and log network requests, and expect no unexpected hosts. Check every link's destination.
4. **Fix and repeat.** Fix what you saw, re-shoot, and compare with the previous set. Two rounds with no visible gain mean you have converged.
