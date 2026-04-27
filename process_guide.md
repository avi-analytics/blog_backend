# Process Guide: India Heat Map for Quarto + GitHub Pages

Note: this document describes the earlier single-repo website layout. The current modular deployment layout is documented in `plan.md`.

This guide replaces the earlier dashboard plan with a tighter product goal:

- Show an India heat map first.
- Let the reader click a city and zoom to a granular city-level heat map.
- Avoid extra widgets, side panels, and analytics unless they are required for navigation.
- Keep the displayed heat information as close to current time as possible.
- Publish the result as a static Quarto-generated site hosted on GitHub Pages.

The core implication is architectural:

- GitHub Pages is static, so all data preparation must happen before publish time.
- Truly current granular Land Surface Temperature from Landsat alone is not reliable enough for a same-day or one-day-late alert product because revisit and cloud cover are limiting factors.
- Therefore the plan should separate:
  - a near-current heat layer for freshness
  - a city-detail layer for granular visual structure

---

## Phase 1: Product Definition

### 1. Define the exact interaction model

**User experience**

1. Reader opens a Quarto blog page.
2. Reader sees an India-wide heat map.
3. Reader clicks a city marker or city polygon.
4. Map zooms to that city.
5. Reader sees a finer-resolution heat layer for that city.

**Non-goals**

- No risk score cards.
- No time series charts on the main page.
- No explanatory widgets unless they support map interaction.
- No notebook-only components.

### 2. Define the freshness target

Use this target explicitly:

- Preferred: same-day data
- Acceptable: up to 1 day delay

This requirement means:

- Do not use Landsat as the only source for the current national alert layer.
- Treat Landsat or GEE-derived city layers as detail-enhancement layers, not the sole current signal.

---

## Phase 2: Data Strategy

### 3. Use a two-layer heat model

Build the product using two complementary layers.

#### A. National current heat layer

**Purpose**

- Show current or near-current heat conditions across India.
- Drive the India-wide first view.

**Candidate sources**

- IMD gridded temperature products if accessible
- Open-Meteo / GFS / ECMWF-derived daily max temperature grids
- NASA or NOAA near-real-time gridded heat products if available in a stable form

**Requirement**

- Refresh daily through an automated build.
- Output should be a static raster tile set or vector grid that can be served from GitHub Pages.

#### B. City detail heat layer

**Purpose**

- Show granular intra-city variation after the reader clicks a city.

**Candidate sources**

- Google Earth Engine with Landsat 8/9 LST for city texture
- Alternative high-resolution city heat baseline derived offline from historical clear scenes

**Requirement**

- Precompute city-specific detail layers for a fixed city list.
- Update them when a newer usable scene is available, but do not block the daily build if a city has no new clear scene.

### 4. Accept the constraint explicitly

Document this rule in the implementation plan:

- Current national heat layer = freshness
- City detail layer = granularity

The city zoom layer does not have to be from the exact same timestamp as the national layer, but it should be recent and visually representative.

---

## Phase 3: Data Preparation Pipeline

### 5. Build a city index for India

Prepare a static dataset of target cities with:

- city name
- state
- centroid
- display zoom level
- boundary GeoJSON
- slug for asset lookup

Start with a limited list such as:

- Delhi
- Mumbai
- Bengaluru
- Chennai
- Hyderabad
- Kolkata
- Ahmedabad
- Pune
- Jaipur
- Surat

### 6. Daily national heat build

Create a script that runs once per day and:

1. Fetches the latest available India-wide heat grid.
2. Clips it to India.
3. Reprojects it to web-friendly coordinates.
4. Exports it as one of:
   - XYZ raster tiles
   - PMTiles
   - a lightweight vector grid if the source resolution is coarse

Recommended output path:

- `assets/tiles/india-current/...`

### 7. City detail build

Create a separate city-layer build process that:

1. Loops through the city index.
2. Loads the city boundary.
3. Queries GEE for the newest acceptable city scene within a recent rolling window.
4. Applies cloud filtering and LST conversion.
5. Exports a city-specific static tile layer.

Recommended output path:

- `assets/tiles/cities/<city-slug>/...`

### 8. Fallback logic for city detail

If no acceptable recent scene exists for a city:

- keep the most recent previously generated city tile set
- record the scene date in metadata

This prevents the Quarto page from breaking when current satellite coverage is poor.

### 9. Publish metadata alongside tiles

For each build, generate metadata files such as:

- `data/india-current.json`
- `data/cities/<city-slug>.json`

Include:

- source name
- observation date
- build date
- city slug
- map bounds
- asset path

This metadata will let the client-side map load the correct tile layer without server logic.

---

## Phase 4: Map-Only Frontend

### 10. Use a single client-side interactive map

Build one map component for the Quarto page using:

- Leaflet, or
- MapLibre GL JS

The map must support:

- India starting view
- city click interaction
- dynamic layer swap from national to city detail
- optional back-to-India reset button

### 11. Keep the UI minimal

Required UI only:

- map
- city click/selection
- small timestamp/source label
- reset button

Avoid:

- dashboards
- tabs
- sidebars full of metrics
- charts unless explicitly added later

### 12. Interaction behavior

Implement the following behavior:

1. Load India-wide heat layer on page open.
2. Render clickable city points or city polygons.
3. On click:
   - zoom to city bounds
   - replace the India layer with the city detail layer
   - update the source/timestamp label
4. On reset:
   - zoom back to India
   - restore the India current layer

---

## Phase 5: Quarto Integration

### 13. Keep Quarto responsible only for page generation

Quarto should:

- generate the page shell
- embed the map container
- include the static JS/CSS assets

Quarto should not:

- compute geospatial data at page render time
- call Earth Engine during page render
- depend on notebook widgets

### 14. Recommended Quarto file structure

Use a structure like:

- `index.qmd`
- `styles.css`
- `assets/js/heatmap.js`
- `assets/data/...`
- `assets/tiles/...`
- `docs/` for rendered output

The JS file should:

- load the city index
- initialize the map
- load the national layer
- swap to city layers on click

---

## Phase 6: Automation and Deployment

### 15. Daily automated build

Set up a GitHub Actions workflow that runs daily and:

1. pulls the latest heat source data
2. rebuilds India layer metadata
3. refreshes city tile assets when newer scenes are available
4. runs `quarto render`
5. publishes `docs/`

### 16. Deployment target

Deploy using GitHub Pages from:

- the `docs/` directory on the default branch

This keeps hosting simple and consistent with Quarto static output.

---

## Phase 7: Validation

### 17. Validate freshness

For each build, confirm:

- national layer observation date is no older than 1 day when data is available
- city detail metadata clearly states the scene date

### 18. Validate map behavior

Before publish, confirm:

- India layer loads correctly
- each configured city can be clicked
- each city zoom loads its corresponding detailed layer
- reset returns to national view

### 19. Validate payload size

Because GitHub Pages is static:

- keep India tiles lightweight
- limit the initial JS bundle
- preload only the India layer
- lazy-load city detail layers only after a click

---

## Final Build Plan

The implementation order should be:

1. Replace the dashboard layout with a map-only Quarto page.
2. Build a static city index for India.
3. Build the daily India-wide current heat layer.
4. Build per-city granular heat layers.
5. Add map interaction that swaps India and city layers.
6. Add metadata labels for source date and freshness.
7. Automate the full pipeline with a daily GitHub Actions run.

---

## Important Decision Rule

If the question is "Can Landsat alone power a near-real-time alert map?" the answer is no.

If the question is "Can GEE still be useful?" the answer is yes, but only for:

- city detail layers
- recent clear-scene updates
- precomputed static assets

For current alerts, the national layer must come from a source that updates at least daily.
