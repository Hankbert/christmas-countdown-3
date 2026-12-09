# Low-poly island

A small floating island you can spin around in your browser. It is a starter
project for the **Grok + Blender + Three.js** chain: Blender builds the 3D
model, Three.js shows it on a web page, and you can ask Grok to change either
part.

Open the page (see [How to view it on a Mac](#how-to-view-it-on-a-mac) below)
and drag to look around. The island turns slowly on its own and bobs a little,
as if it were floating.

![A low-poly island with a cottage, trees and clouds](preview.png)

## What’s in this folder

| File | What it is |
| --- | --- |
| `blender/build_island.py` | A Python script that Blender runs to *build* the island. |
| `island.glb` | The finished 3D model (the grass, rock, house, trees and clouds, plus their colours). |
| `index.html` | The web page (the sky background, the caption, and the hook-up to Three.js). |
| `main.js` | The JavaScript that loads the model, lights it, and lets you orbit the camera. |
| `preview.png` | A still picture of the starting view. |

You do **not** need Blender installed just to look at the island in a browser.
You only need Blender if you want to rebuild or edit the model.

## How the pieces fit together

1. **The Blender script** starts from an empty scene and constructs everything
   with simple shapes: a faceted green top, a rocky underside that tapers to a
   point, five trees (pines made of cones, round trees made of icosahedrons), a
   little house with a pitched roof, a door, a window and a chimney, and two
   puffy clouds. Each object has a clear name and a flat colour. When the
   script finishes, it exports `island.glb`.

2. **`island.glb`** is a glTF Binary file — a compact, standard format for 3D
   on the web. You can open the same file in Blender, in a browser, or in many
   other 3D tools. If you rebuild the script, this file is overwritten.

3. **The web page** loads Three.js (a 3D library) from a CDN, then loads
   `island.glb`. It adds a warm sun with soft shadows, a sky-coloured fill
   light, and a CSS gradient for the sky. The island slowly auto-rotates
   (this pauses while you drag) and bobs gently; the clouds bob on their own.

The colours and sizes live in a **SETTINGS** section at the top of
`build_island.py`, so you can tweak a number, rerun the script, and refresh
the page.

## How to view it on a Mac

Don’t double-click `index.html`. Browsers treat a file you open that way as a
local document, and they block the page from loading the 3D model (and the
Three.js library modules) for security reasons. You would get a blank sky,
or an error in the developer console.

Instead, serve the folder with Python — macOS already includes it — and open
the page through `http://localhost`:

1. Open **Terminal**.
2. Go to this folder. If it lives in your Sandbox, that is typically:

   ```bash
   cd ~/Sandbox/lowpoly-island
   ```

   (Use the real path if you put it somewhere else.)

3. Start a tiny local web server:

   ```bash
   python3 -m http.server 8000
   ```

4. In your browser, open [http://localhost:8000](http://localhost:8000).

Leave the Terminal window open while you look. When you are done, press
`Control+C` in Terminal to stop the server.

## How to open the model in Blender

If you have [Blender](https://www.blender.org/download/) installed (the free
4.x version is fine):

1. Open Blender and, if you like, delete the default cube.
2. Choose **File → Import → glTF 2.0 (.glb/.gltf)**.
3. Select `island.glb` in this folder.

You can orbit the island in the 3D Viewport the same way you would any other
model. This is handy if you want to inspect an object’s name or move a tree
by hand, then re-export. For repeatable changes, editing the script is
usually easier.

## How to rebuild the island from the script

### From Terminal (handy once you are used to it)

In this folder, on a Mac where Blender is in Applications:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --python blender/build_island.py
```

The `-b` flag means “run in the background, no window.” It will print
`Exported …/island.glb` when it is done. Refresh the browser page to see
the new model.

### From Blender’s Scripting tab (handy while you experiment)

1. Open Blender.
2. Switch to the **Scripting** workspace (tab at the top).
3. Choose **Open** and pick `blender/build_island.py`.
4. Click **Run Script**.

The script writes `island.glb` next to `index.html`. If you opened the
`.py` file from this project, that path is detected automatically. It also
clears the scene first, so it is safe to run over and over.

## Ideas for what to ask Grok next

Once you can view the island and have rebuilt it once, these make good
follow-up requests:

- **A little windmill** on the grass, with sails that slowly turn in the
  browser.
- **Night mode** — a darker sky, a moon, and a warm glow in the cottage
  window, maybe with a key to switch between day and night.
- **Water** around or under the island: a calm disc of sea, or a small
  waterfall spilling off one edge.
- **A stone path** from the door, or a tiny vegetable garden, so the house
  feels lived in.

You can also ask for smaller tweaks, like “make the roof blue” or “add a
third cloud,” which is often just a short edit to the Blender script.
