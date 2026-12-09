# Christmas countdown island

A small floating island you can spin around in your browser, dressed for
Christmas. Blender builds the 3D models, Three.js shows them on a web page,
and a card along the bottom counts down to **December 17, 2026, 4:30 p.m.
America/Toronto**. Each calendar day shows one public-domain King James verse,
as ordinary HTML text so it stays sharp on a phone. After that moment the card
stays on **You're off.**

The original island still spins. If your system asks for reduced motion, the
spin, the bob, and the twinkling lights stop; you can still drag to look around.

Open the page (see [How to view it on a Mac](#how-to-view-it-on-a-mac) below)
and drag to look around.

![A low-poly island with a cottage, trees and clouds](preview.png)

## What’s in this folder

| File | What it is |
| --- | --- |
| `blender/build_island.py` | A Python script that Blender runs to *build* the island. |
| `blender/build_christmas.py` | A Python script that builds the Christmas props (trees, presents, lights, and the rest). |
| `island.glb` | The island model (the grass, rock, house, trees and clouds). |
| `christmas.glb` | The Christmas props, loaded beside the island. |
| `index.html` | The web page: sky, the reading card, and the hook-up to Three.js. |
| `main.js` | Loads both models, lights the scene, spins the view, and updates the countdown. |
| `verses.js` | The vacation instant and one exact KJV verse for each day. |
| `netlify.toml` | Tells Netlify this folder is a static site. Nothing here deploys on its own. |
| `preview.png` | A still picture of the scene. |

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

3. **The Christmas script** builds a separate `christmas.glb` the same way:
   two decorated trees, wrapped presents, a sled, a snowman, candy canes, a
   wreath, stockings, lanterns, snow, and strings of lights. The page parents
   that group to the island so it bobs and spins with it. The verse is not
   painted onto a model; it is HTML text in the card.

4. **The web page** loads Three.js (a 3D library) from a CDN, then loads
   `island.glb` and `christmas.glb`. It adds a warm sun with soft shadows, a
   sky-coloured fill light, and a CSS gradient for the sky. The view slowly
   auto-rotates (this pauses while you drag) and the island bobs gently; the
   clouds bob on their own. The card reads the clock in America/Toronto.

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

The Christmas props are a second script, and they do not change the island:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --python blender/build_christmas.py
```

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
