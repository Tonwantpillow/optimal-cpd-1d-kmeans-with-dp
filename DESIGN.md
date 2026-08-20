---
name: Optimal CPD using 1D-Kmeans with Dynamic Programming
description: A comparison-first research workbench for evidence-led grading experiments.
colors:
  application-bg: "#f6f7f9"
  surface: "#ffffff"
  surface-muted: "#fafafa"
  ink: "#18181b"
  ink-muted: "#62626a"
  ink-soft: "#71717a"
  rule: "#e4e4e7"
  rule-strong: "#d4d4d8"
  accent: "#006fee"
  accent-soft: "#eaf4ff"
  success: "#15803d"
  success-soft: "#ecfdf3"
  warning: "#a16207"
  warning-soft: "#fffbeb"
  danger: "#b42318"
  danger-soft: "#fff1f0"
typography:
  display:
    fontFamily: "SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, Thonburi, Noto Sans Thai, Leelawadee UI, monospace"
    fontSize: "clamp(13px, 1.35vw, 18px)"
    fontWeight: 650
    lineHeight: 1.35
    letterSpacing: "-0.02em"
  title:
    fontFamily: "SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, Thonburi, Noto Sans Thai, Leelawadee UI, monospace"
    fontSize: "14px"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "-0.01em"
  body:
    fontFamily: "SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, Thonburi, Noto Sans Thai, Leelawadee UI, monospace"
    fontSize: "11px"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, Thonburi, Noto Sans Thai, Leelawadee UI, monospace"
    fontSize: "10px"
    fontWeight: 650
    lineHeight: 1.45
rounded:
  sm: "8px"
  md: "10px"
  lg: "14px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
  card-surface:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "16px 18px"
  input-default:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
  chip-accent:
    backgroundColor: "{colors.accent-soft}"
    textColor: "{colors.accent}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "4px 8px"
---

# Design System: Optimal CPD using 1D-Kmeans with Dynamic Programming

## Overview

**Creative North Star: "The Evidence Workbench"**

This system treats the interface as a precise research instrument: evidence is ranked before it is decorated, controls stay predictable, and the strongest visual emphasis belongs to the current comparison result. The atmosphere is quiet, technical, and trustworthy rather than theatrical.

HeroUI supplies familiar component behavior while the project-specific layer sets a dense mono research voice, restrained cobalt accents, compact tables, and terminal-grade execution detail. The project avoids dashboard ornament, invented charts, and unfamiliar interaction metaphors.

**Key Characteristics:**

- Comparison-first hierarchy with supporting evidence directly below.
- Compact, high-information surfaces with generous outer breathing room.
- Cobalt reserved for primary action, focus, and winning evidence.
- Semantic success, warning, and danger colors used only when the data warrants them.
- A dark execution-log system preserved as a distinct technical instrument.

## Colors

The palette combines cool paper-like neutrals with one clear cobalt accent and low-saturation semantic states.

### Primary

- **Instrument Cobalt**: Primary actions, focus, active evidence, and the application mark.
- **Cobalt Wash**: Selected rows, accent chips, and quiet information emphasis.

### Neutral

- **Research Paper**: Main surface and table-cell background.
- **Cool Canvas**: Application background that separates surfaces without heavy shadows.
- **Carbon Ink**: Primary text and high-confidence numeric output.
- **Measured Gray**: Supporting copy, metadata, and help text; keep small text at accessible contrast.
- **Hairline Rule**: Structural borders, row dividers, and grid boundaries.

### Named Rules

**The One Accent Rule.** Cobalt is the only general-purpose accent; semantic colors must communicate status, not decoration.

**The Evidence Color Rule.** Warning and danger washes appear only around warnings, zero-value factors, and errors that change interpretation.

## Typography

**Display Font:** SF Mono-compatible terminal stack with Thai-capable fallbacks  
**Body Font:** The same terminal stack  
**Label/Mono Font:** The same terminal stack

**Character:** A single technical voice keeps formulas, scores, labels, and interface copy aligned. Hierarchy comes from weight, size, spacing, and color rather than mixing type families.

### Hierarchy

- **Display:** Responsive, compact, semibold; reserved for the exact project name.
- **Title:** Bold and tight; section titles and evidence headings.
- **Body:** Compact with a relaxed line height; descriptive copy, warnings, and table content.
- **Label:** Small and semibold; metadata, control labels, and table headers.

### Named Rules

**The Numeric Alignment Rule.** Scores, timing, ranks, and Omega values use tabular numerals and right alignment where comparison benefits.

## Layout

The workspace is a centered fluid canvas capped at 1540px. The run context is a four-part strip at large widths, becomes two columns below 1180px, and stacks below 800px. Results follow a strict sequence: ranked comparison, factor evidence, grade and student tables, then provenance.

Desktop execution-log mode begins above 800px and splits the app and log into two work areas. At 800px and below, the log becomes a nearly full-viewport drawer. Wide comparison and grade tables scroll inside their own containers; the three-column student table fits the mobile surface.

Spacing uses an 8px-centered rhythm, with compact internal gaps and 14px separation between major evidence blocks. Mobile keeps at least 10px outer padding and preserves thumb-sized controls.

## Elevation & Depth

The system is flat by default. Borders and tonal differences carry most structure; diffuse shadows are reserved for the run-context card, active upload state, log toggle, and execution drawer.

### Shadow Vocabulary

- **Context Lift:** A faint ambient shadow that separates the input strip from the canvas.
- **Active Upload Lift:** A soft cobalt-tinted lift used only during drag-over.
- **Instrument Float:** A darker structural shadow for the fixed log toggle and execution drawer.

**The Flat-by-Default Rule.** Repeated result surfaces use borders, not stacked card shadows.

## Shapes

Major research surfaces use gently rounded 14px corners. Controls and status messages use 8–10px corners, while chips and badges use pill geometry. Hairline borders define dense structures; clipping is reserved for tables, factor strips, and the execution drawer.

## Components

### Buttons

- **Primary:** Cobalt, compact, and unmistakable; reserve it for the next decisive action.
- **Outline:** Neutral surface and rule-colored border for exports and secondary actions.
- **Ghost:** Low-emphasis utility actions inside existing context.
- **Focus:** Keep the HeroUI focus treatment visible against both light surfaces and the dark log.

### Chips

- **Style:** Soft tonal fills with compact labels; they summarize status or identify the winning method.
- **State:** Accent for selected/winning evidence, semantic color only for actual status.

### Cards / Containers

- **Corner Style:** Gently rounded research surfaces.
- **Background:** White on the cool canvas.
- **Shadow Strategy:** Flat at rest; only the run context receives a faint lift.
- **Border:** One-pixel cool-neutral rules.

### Inputs / Fields

- **Style:** Compact HeroUI input using the mono stack and clear full-width labels.
- **Focus:** Cobalt focus indication; validation uses danger semantics.
- **Disabled:** Preserve legibility while making unavailable actions visibly inactive.

### Dense Data Tables

HeroUI Table supplies accessible table behavior. Sticky headers, right-aligned metrics, tabular numerals, scroll containers, and a quiet cobalt winner row make comparison efficient without inventing charts.

### Execution Log

The execution log is a dark fixed instrument with a terminal timeline, status toolbar, elapsed time, and anchorable trace entries. Preserve its visual grammar, information order, Escape behavior, and desktop split breakpoint.

## Do's and Don'ts

### Do:

- **Do** lead result screens with ranked evidence and the current winner.
- **Do** use HeroUI primitives for interactive controls, cards, chips, inputs, and tables.
- **Do** preserve horizontal scrolling for dense tables instead of compressing metrics beyond recognition.
- **Do** keep the exact project name and execution-log system intact.

### Don't:

- **Don't** replace comparison evidence with a grid of isolated metric cards.
- **Don't** introduce gradients, decorative charts, or visual metaphors without data or product purpose.
- **Don't** use semantic colors as general accents.
- **Don't** animate layout properties such as width, margin, or padding.
