---
name: Wine & Terroir Atlas
description: Личный винный и терруарный атлас в картографической эстетике chartbook_geoeconomics (Vintage Atlas)
colors:
  crimson-archival: "#A82024"
  prussian-deep: "#293F4D"
  prussian-faded: "#3F5A6A"
  verdigris-oxidised: "#4F682C"
  amber-burnt: "#B5851D"
  brass-patina: "#B89334"
  paper-vellum: "#FDEDD0"
  paper-card: "#FFF6E3"
  paper-warm: "#F5DFB8"
  map-land: "#FDEDD0"
  map-relief: "#EFE0BF"
  map-slope: "#E2CFA8"
  map-forest: "#CFC681"
  map-water: "#C4D4D6"
  ink-primary: "#221E1A"
  ink-secondary: "#544739"
  foxing-border: "#C8B48E"
typography:
  display:
    fontFamily: "'SB Sans Interface', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "1.08rem"
    fontWeight: 700
    lineHeight: 1.28
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.92rem"
    fontWeight: 700
    lineHeight: 1.35
    letterSpacing: "0.03em"
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.80rem"
    fontWeight: 600
    lineHeight: 1.35
rounded:
  sm: "4px"
  md: "8px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "26px"
components:
  button-primary:
    backgroundColor: "{colors.crimson-archival}"
    textColor: "{colors.paper-card}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-secondary:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  pill-filter:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.sm}"
    padding: "6px 11px"
  pill-filter-active:
    backgroundColor: "{colors.prussian-deep}"
    textColor: "{colors.paper-card}"
    rounded: "{rounded.sm}"
    padding: "6px 11px"
  atlas-card:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.md}"
    padding: "16px"
---

# Design System: AZ Wine Diary & Terroir Atlas

## Overview

**Creative North Star: "The Cartographer's Cellar Ledger (`Vintage Atlas`)"**

AZ Wine Diary treats a personal wine tasting collection as a living cartographic publication. Rather than presenting tasted bottles as dark-mode SaaS cards or generic rating tiles, the interface pairs a strict North-Up (`N ↑`) 4-level semantic Leaflet map plate (`#atlasLeafletMap`) with a structured archival terroir passport, a dynamic Taste Compass, and an interactive diary ledger.

Every surface evokes engraved survey plates printed on warm cotton vellum: `2px` charcoal-sepia frames, overprinted ink header banners, faded Prussian slate-blue river networks, limestone escarpment contours, metric scale bars, and haloed cartographic typography.

**Key Characteristics:**
- 4-level semantic cartographic plate (`Z2–Z4` Countries → `Z5–Z7` Relief & Macro Regions → `Z8–Z11` Sub-regions & Appellations → `Z12–Z17` Cadastral Parcels 1:25 000 with SRTM contours and solar exposure vectors `☀️`).
- Warm archival paper hierarchy (`#F5F2E6` canvas, `#FDF5E6` card stock, `#EFEAD8` toolbar strips) paired with deep charcoal-sepia ink (`#2F2926`).
- Wine-style semantic coding grounded in archival ink pigments: Archival Crimson (`#8A0D2F`) for red wines, Faded Prussian Blue (`#3B6E8F`) for white wines, and Burnt Amber (`#C85A17`) for sparkling wines.
- Crisp system grotesque (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`) across UI controls, cartographic labels, and tabular numeric columns (`tabular-nums`).

## Colors

The palette combines archival vellum neutrals with mineral cartographic pigments.

### Primary
- **Archival Crimson** (`#8A0D2F`): Primary action buttons, red wine parcel pins, active map-mode tabs, and the terroir passport header band.
- **Deep Map-Plate Blue** (`#2C4F6B`): Cartographic plate header band, active region pills, and external Vivino links.

### Secondary
- **Faded Prussian Blue** (`#3B6E8F`): White wine parcel markers (Chardonnay, Aligoté, Pinot Blanc, Chenin Blanc) and river/water typography.
- **Burnt Amber** (`#C85A17`): Sparkling wine markers (Champagne Grand Cru, Crémant de Bourgogne, Corpinnat) and star rating highlights.

### Tertiary
- **Oxidised Verdigris** (`#4A6B52`): Save confirmation indicators and tasting session accents.
- **Patina Brass** (`#B8963E`): Keyboard `:focus-visible` rings, active marker halos, and selection highlights.

### Neutral
- **Vellum Field** (`#F5F2E6`): Root page background.
- **Light Parchment Card** (`#FDF5E6`): Primary surface for the map plate, terroir dossier, and ledger table.
- **Warm Toolbar Strip** (`#EFEAD8`): Secondary neutral layer for filter bars, map toolbars, and footers.
- **Map Cartographic Fills** (`#F3EDE0` land, `#E3D9C6` escarpment relief, `#D8CCB4` sub-appellation slope, `#DCE0D3` forest/park, `#A8BCC9` water body with `#7C98AB` shoreline).
- **Charcoal-Sepia Ink** (`#2F2926`): Primary text, table headers, and `2px` structural borders.
- **Slate-Umber Secondary Ink** (`#484E4F`): Subtitles, metadata captions, and secondary specifications (`>= 7:1` contrast on parchment).

### Named Rules
**The Pigment-Means-Style Rule.** Archival Crimson (`#8A0D2F`), Faded Prussian Blue (`#3B6E8F`), and Burnt Amber (`#C85A17`) encode wine styles (Red, White, Sparkling) across map pins, legend swatches, and table badges. Never repurpose these three pigments for unrelated decorative chrome.

**The Haloed Cartographic Label Rule.** Every text label placed over the map canvas must carry a `#FDF5E6` stroke halo so commune and parcel names remain legible across rivers, roads, and appellation boundaries.

## Typography

**Display & UI Font:** `-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif` (paired with `'Courier New', monospace` for catalog codes and coordinates)

**Character:** A crisp, high-legibility humanist grotesque that bridges dense statistical tables, Russian/French/Spanish/Italian/German cartographic nomenclature (*lieux-dits*, communes, appellations), and compact mobile/desktop UI controls.

### Hierarchy
- **Display** (`700`, `1.25rem`, `1.25` line-height, `-0.01em` tracking): Application title in the sticky top bar.
- **Headline** (`700`, `1.08rem`, `1.28` line-height): Selected bottle title in the dossier and top-level section headings.
- **Title** (`700`, `0.92rem`, `1.35` line-height, `0.03em` tracking, uppercase): Overprinted `.qcard-header` bands on primary plates.
- **Body** (`400` / `500`, `0.9375rem`, `1.5` line-height): Tasting notes, soil descriptions, and ledger cells.
- **Label** (`600`, `0.80rem`, `1.35` line-height): Filter pills, region presets, specification keys, and scale-bar readouts.

### Named Rules
**The Tabular Vintage & Coordinate Rule.** All vintages (`2018`, `2022`), alcohol percentages (`13.0%`), ratings (`4.5 / 5.0`), coordinates (`46.993° N`), and Vivino IDs must apply `font-variant-numeric: tabular-nums`.

**The Self-Standing Heading Rule.** Headings never carry an uppercase kicker, eyebrow, or decorative `01 / 02` number above them; `.qcard-header` bands and `<h2>` headings carry their own hierarchy directly.

## Layout

The interface uses a `1480px` maximum container (`20px` horizontal padding on desktop, `12px` on mobile) structured around an immediate operational first viewport:
- **Sticky Top Atlas Bar**: Brand title, live collection counter (`AZ Wine Diary · N вин`), primary `+ Добавить бутылку` trigger, and 1-click JSON export.
- **First-Viewport Split Workspace (`grid-template-columns: minmax(0, 1.85fr) minmax(340px, 1fr)`, `18px` gap)**:
  - Left `2/3`: Interactive Cartographic Plate (`#atlasLeafletMap`) with clean header filter (`Дневник`, `Все вина`, `Фавориты`, `С оценкой`, `Красные`, `Белые`, `Игристые`), `Рельеф / Спутник` basemap toggle, 4-level semantic zoom breadcrumbs, and legend ribbon.
  - Right `1/3`: Active Bottle & Terroir Dossier displaying the bottle label gallery, grape variety and dosage/ABV badges at the very top, 4-component personal ratings for Artem and Anya, terroir passport table, and live-saved tasting notes.
- **Taste Compass & Archival Ledger**: Dynamic summary of favorite communes, styles, and next-step terroir recommendations (`#tasteSummaryRecommendation`), followed by a searchable, filterable catalog of all bottles.

## Elevation & Depth

Surfaces combine crisp `2px solid #2F2926` ink framing with a soft directional plate shadow and tonal parchment layering (`#F5F2E6` page -> `#FDF5E6` card -> `#EFEAD8` toolbar strip).

### Shadow Vocabulary
- **Atlas Plate Shadow** (`box-shadow: 0 6px 18px rgba(47, 41, 38, 0.10), 0 2px 6px rgba(59, 110, 143, 0.12)`): Applied to top-level `.atlas-card` and `.session-card` containers.
- **Control Hover Lift** (`box-shadow: 0 3px 8px rgba(47, 41, 38, 0.12)` with `translateY(-1px)`): Applied to `.btn` controls on hover.

### Named Rules
**The No-Nested-Card Rule.** Inside a bordered `.atlas-card`, child sections (map toolbars, legend ribbons, rating rows, specification tables, and note editors) must separate via `1px` horizontal rules (`#C4B69A` / `#DFD5C0`) and tonal background strips rather than nesting a bordered card inside a bordered card.

## Shapes

- **Primary Plates & Cards**: `8px` border radius (`--radius-md`) with `2px solid #2F2926` structural borders and full-bleed top header bands (`.qcard-header`).
- **Buttons, Inputs & Filter Pills**: `4px` border radius (`--radius-sm`) with `1px`–`1.5px` borders.
- **Cartographic Markers**: Distinct geometric silhouettes by wine style — circles for Red wines, rounded squares for White wines, and rotated diamonds for Sparkling wines — each framed by a `2px` `#FDF5E6` stroke.

## Components

### Buttons (`.btn`, `.btn-primary`)
- **Shape:** Gently rounded corners (`4px` radius) with `1.5px solid #2F2926` border and `8px 14px` padding.
- **Primary:** Archival Crimson (`#8A0D2F`) fill with `#FDF5E6` text; darkens to `#6E0924` on hover with `-1px` vertical lift.
- **Secondary:** Light Parchment (`#FDF5E6`) fill with `#2F2926` text; shifts to `#EFEAD8` on hover.

### Filter & Region Pills (`.pill-btn`)
- **Style:** Compact (`6px 11px` padding, `4px` radius, `0.80rem` weight `600`) with `1px solid #7A7267` border on `#FDF5E6`.
- **State:** Active region/filter state fills with Deep Map-Plate Blue (`#2C4F6B`) or Archival Crimson (`#8A0D2F`) and `#FDF5E6` text.

### Cards / Containers (`.atlas-card`, `.session-card`)
- **Corner Style:** `8px` radius.
- **Background:** `#FDF5E6` with `#EFEAD8` utility bars.
- **Border:** `2px solid #2F2926` with top `.qcard-header` banner.
- **Internal Padding:** `16px` body padding (`11px 16px` on header bars).

### Inputs / Fields (`.form-input`, `.search-input`, `.notes-textarea`)
- **Style:** `1.5px solid #8A8175` border on warm white `#FFFDF7`, `4px` radius, `8px 11px` padding.
- **Focus:** Border shifts to `#2C4F6B` with a `2px solid #B8963E` focus-visible ring.

### Interactive Cartographic Plate (`#atlasLeafletMap`)
- **Behavior:** Strict North-Up (`N ↑`) Leaflet map supporting 4-level semantic zoom (`Z2–Z17`), 1-click regional bounding-box presets, `Рельеф / Спутник` basemap switching, and coordinate picking when logging a new bottle.

## Do's and Don'ts

### Do:
- **Do** use the Vintage Atlas cartographic palette (`#F3EDE0` land, `#E3D9C6` slope relief, `#DCE0D3` forest, `#A8BCC9` water, `#7C98AB` shoreline) on all map layers.
- **Do** store all canonical bottle attributes declaratively in `wines_data.json` (`Single Source of Truth`).
- **Do** keep credentials strictly outside the repository in `.env` when running `sync_vivino.py`.

### Don't:
- **Don't** nest bordered cards inside `.atlas-card` containers; use horizontal hairline dividers (`#DFD5C0`) and tonal bands (`#EFEAD8`) instead.
- **Don't** place uppercase kickers/eyebrows or `01 / 02` section numbers above headings.
- **Don't** hardcode per-bottle `if/elif` patches in `index.html` or `codex/build_authentic_terroir_geojson.py`.
