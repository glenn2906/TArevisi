---
name: Precision Technical Interface
colors:
  surface: '#f7f9fb'
  surface-dim: '#d8dadc'
  surface-bright: '#f7f9fb'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f4f6'
  surface-container: '#eceef0'
  surface-container-high: '#e6e8ea'
  surface-container-highest: '#e0e3e5'
  on-surface: '#191c1e'
  on-surface-variant: '#434655'
  inverse-surface: '#2d3133'
  inverse-on-surface: '#eff1f3'
  outline: '#737686'
  outline-variant: '#c3c6d7'
  surface-tint: '#0053db'
  primary: '#004ac6'
  on-primary: '#ffffff'
  primary-container: '#2563eb'
  on-primary-container: '#eeefff'
  inverse-primary: '#b4c5ff'
  secondary: '#565e74'
  on-secondary: '#ffffff'
  secondary-container: '#dae2fd'
  on-secondary-container: '#5c647a'
  tertiary: '#46566c'
  on-tertiary: '#ffffff'
  tertiary-container: '#5e6e85'
  on-tertiary-container: '#e9f0ff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dbe1ff'
  primary-fixed-dim: '#b4c5ff'
  on-primary-fixed: '#00174b'
  on-primary-fixed-variant: '#003ea8'
  secondary-fixed: '#dae2fd'
  secondary-fixed-dim: '#bec6e0'
  on-secondary-fixed: '#131b2e'
  on-secondary-fixed-variant: '#3f465c'
  tertiary-fixed: '#d3e4fe'
  tertiary-fixed-dim: '#b7c8e1'
  on-tertiary-fixed: '#0b1c30'
  on-tertiary-fixed-variant: '#38485d'
  background: '#f7f9fb'
  on-background: '#191c1e'
  surface-variant: '#e0e3e5'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 48px
    fontWeight: '700'
    lineHeight: '1.2'
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: '1.3'
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.3'
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: '1.4'
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: '1.6'
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.5'
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
  label-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '500'
    lineHeight: '1'
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: '1'
    letterSpacing: 0.03em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  base: 4px
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
  container-max: 1440px
  gutter: 24px
  margin-mobile: 16px
---

## Brand & Style

This design system is engineered for laboratory, industrial, and high-precision environments where clarity and data integrity are paramount. The aesthetic is rooted in **Minimalism** with a **Corporate/Modern** backbone, prioritizing high legibility and reduced cognitive load. 

The interface evokes a sense of clinical reliability and technological sophistication. It balances the coldness of industrial software with an accessible, human-centric approach through generous whitespace and soft geometry. The target audience includes researchers, lab technicians, and industrial engineers who require a tool that feels like a professional instrument—precise, stable, and unobtrusive.

## Colors

The palette is anchored by a sterile yet welcoming base of High-Reflectance White and Slate Gray. 

- **Primary (Ocean Blue):** Used for primary actions, active states, and essential focal points. It conveys trust and digital precision.
- **Secondary (Deep Slate):** Applied to high-level navigation, headers, and primary text to provide a grounded, professional structure.
- **Tertiary (Muted Blue-Gray):** Reserved for secondary information, metadata, and decorative UI elements.
- **Neutral (Cloud/Ice):** #F8FAFC serves as the primary canvas, providing enough contrast against pure white cards to create a distinct information hierarchy without visual noise.
- **Semantic Colors:** Success (Emerald), Warning (Amber), and Error (Rose) must follow a desaturated, professional profile to match the technical tone.

## Typography

The typography system utilizes **Inter** for its exceptional legibility in data-heavy environments and its neutral, systematic character.

Headlines should use tighter letter-spacing and heavier weights to establish clear landmarks. Body text is optimized for long-form reading and data scanning with a standard 1.5x line height. Labels for metrics and table headers should utilize the `label-sm` style with increased tracking to differentiate them from interactive text. In mobile contexts, font sizes scale down to preserve screen real estate while maintaining touch-target integrity.

## Layout & Spacing

The design system employs a **Fluid Grid** approach within a maximum container width of 1440px. The spacing rhythm is built on a 4px baseline, ensuring all components and layouts are mathematically consistent.

- **Desktop:** 12-column grid with 24px gutters.
- **Tablet:** 8-column grid with 16px gutters.
- **Mobile:** 4-column grid with 16px gutters and 16px side margins.

Information density should be "Comfortable" by default. For data-intensive views (like laboratory results tables), a "Compact" mode can be toggled, reducing internal padding from `md` (16px) to `sm` (8px).

## Elevation & Depth

To maintain a clean, technical appearance, this design system uses **Tonal Layers** combined with **Ambient Shadows**.

1.  **Floor (Level 0):** Background (#F8FAFC).
2.  **Surface (Level 1):** White (#FFFFFF) cards and panels. These use a very soft, diffused shadow: `0 4px 6px -1px rgba(15, 23, 42, 0.05)`.
3.  **Raised (Level 2):** Hover states and active dropdowns. These use a more pronounced shadow: `0 10px 15px -3px rgba(15, 23, 42, 0.08)`.
4.  **Overlay (Level 3):** Modals and high-priority alerts. Shadows are deep and wide: `0 20px 25px -5px rgba(15, 23, 42, 0.1)`.

Borders are used sparingly, primarily as low-contrast outlines (#E2E8F0) to define boundaries on white-on-white layouts.

## Shapes

The shape language balances the rigid nature of laboratory data with modern "soft-tech" aesthetics.

- **Standard Elements:** Buttons, inputs, and small components use `rounded-md` (0.5rem).
- **Containers:** Main content cards and dashboard modules use `rounded-xl` (1.5rem) to create a soft, distinctive silhouette.
- **Visual Style:** All icons should follow the Lucide-react style: 2px stroke width, rounded caps, and corners, ensuring they feel integrated with the UI's geometry.

## Components

- **Buttons:** Primary buttons are solid Ocean Blue (#2563EB) with white text. Secondary buttons use a subtle Slate Blue outline. Active states should involve a slight darkening of the fill color, not a scale effect.
- **Input Fields:** Fields use a 1px border (#CBD5E1). On focus, the border shifts to Primary Blue with a 3px soft outer glow (ring).
- **Cards:** White background, `rounded-xl` corners, and Level 1 ambient shadow. Content within cards should follow the 16px or 24px padding rule.
- **Chips/Tags:** Used for status indicators (e.g., "In Progress," "Complete"). They should use desaturated background tints of the semantic colors with high-contrast text.
- **Lists & Tables:** Use horizontal dividers (#F1F5F9) only. Avoid vertical lines to keep the interface airy. Row hovers should trigger a #F8FAFC background change.
- **Iconography:** Use 24px bounding boxes for all icons. Stroke colors should match the text color they accompany to maintain visual unity.
- **Progress Indicators:** Use thin, linear bars for long-running lab processes, utilizing a subtle pulse animation rather than high-speed movement.
