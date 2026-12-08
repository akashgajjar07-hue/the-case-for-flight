# Asset manifest

Every picture and 3D model on the redesigned site, and how it was made. All subjects are concepts: no real aircraft,
site, route, landmark, brand or lettering, and no performance or safety claim.

## Concept key art (`web/public/assets/art/`)

Generated with an OpenAI image model through ChatGPT for this project; exact model version and prompts are not available.
No claim is made that these images are free of third-party rights. Shown only at or below their native size.

| Asset | Native size | Retouch | Usage | Alt text |
|---|---|---|---|---|
| `hero-desktop` | `1672 × 941` | none | Home, wide screens | A white delivery drone hovers over a bright logistics forecourt beside a van and one parcel on a stand. |
| `hero-mobile` | `941 × 1672` | a small emblem on the van grille removed | Home, phones | The same scene composed for a tall screen. |
| `weather-sky` | `1672 × 941` | none | Weather and Risk | A white delivery drone resting in front of a low logistics building under a clear sky. |

Each is shown with the caption "Concept artwork. Fictional site; not a real aircraft or location."

## Studio renders (`web/public/assets/renders/`)

Made from `art/blender/render_studio.py` in Blender `5.2.5` (Cycles, AgX, softbox lights, transparent background,
`128` samples; the exploded still from `render_stills.py`). Edges are softly faded on export. MIT licence, like the code.

| Assets | Usage |
|---|---|
| drone three-quarter, with parcel, side, top, exploded, sprite | Inside the Drone, parcel test |
| van and courier van: three-quarter, side, sprite | Parcel test, service steps |
| parcel | Small use |

## 3D model (`web/public/assets/models/drone.glb`)

From `art/blender/drone.py` and `export_assets.py`; meshopt compressed, `1.48` MB, nine named part groups, decoder bundled
with the site. Lighting in the browser is the generated `RoomEnvironment` from three.js (MIT). The interaction design drew
on the supplied "drone studio `02`" concept; its geometry is not used.

## Line illustration and charts

Drawn in code (`web/src/site/lineart.ts` and the page scripts). No external artwork.

## Retired, not shipped

Earlier procedural 3D scenes (hero campus, loading bay, campus kits, vehicle models) are kept in `art/retired/` and the
scripts in `art/blender/`. None is loaded by the website.
