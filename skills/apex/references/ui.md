# UI

A UI is done only when you have seen it render.

- **Oracle:** run the app and capture screenshots (Playwright or the host's browser) at a phone width (~390px) and a desktop width (~1440px), in light and dark when both exist. Read the console for errors.
- **States:** empty, loading, error, one item, many items, very long text, unbreakable strings, missing fields, slow network. Each renders sensibly.
- **Accessibility (WCAG 2.2 AA):** semantic elements first; every control reachable and operable by keyboard with a visible focus ring; labels on inputs and icon buttons; text contrast at least 4.5:1 (3:1 for large text and UI parts); touch targets at least 24px, 44px preferred; colour never the only signal; `prefers-reduced-motion` respected.
- **Motion:** animate only with a purpose (feedback, continuity, orientation). UI transitions take 150–300 ms, easing out on enter and in on exit. Animate `transform` and `opacity` only. Every animation is interruptible. Keyboard-repeated and high-frequency actions stay still.
- **Stability:** reserve space for images, fonts and async content so nothing shifts; controls stay where the user is about to click.
- **Performance:** 60 fps interactions, no long tasks on input, below-the-fold content lazy-loaded.
- **Taste:** one clear hierarchy per screen, a consistent spacing and type scale, restraint with colour, borders and shadows. Match the existing design system before inventing.
- **Mobile:** safe-area insets, inputs at least 16px so the page does not zoom, sticky elements that survive the virtual keyboard.
