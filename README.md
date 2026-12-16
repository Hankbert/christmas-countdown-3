# Christmas countdown village

A floating low-poly island you can spin around in your browser, with a
little Dickens high street on it at dusk. Blender builds the 3D models,
Three.js shows them on a web page, and a card along the bottom counts down to
**December 16, 2026, 4:30 p.m. America/Toronto**. Each calendar day shows one
public-domain King James verse, as ordinary HTML text so it stays sharp on a
phone. After that moment the card stays on **You're off.**

The village on the `dickens-village` branch brings the shopfronts from
christmas-countdown-2 onto a bigger island as low-poly buildings. There are
six of them now, standing on the six points of a hexagon around the town tree,
each facing outward so a different shop comes round as the island turns. The
island keeps its irregular outline and the stone sidewalk stays circular.
Each shop has a Victorian name on its sign, in a typeface of its own:

| Building | Sign | Lettering |
| --- | --- | --- |
| Toys | Caleb Plummer, Toy Maker | Sancreek (carnival woodtype) |
| Books | Mr. Brownlow's Books | Playfair Display SC |
| Curiosity shop (new) | The Old Curiosity Shop | IM Fell English |
| Bakery (was the Baker) | Fezziwig's Bakery | Cinzel |
| Inn (new) | The Star & Manger Inn | Unifraktur (blackletter) |
| Linen | Pumblechook & Co., Linen Drapers | Pinyon Script (copperplate) |

There are lamp posts, decorated trees and presents in the gaps, loosely
placed, a big town tree in the middle, a snowman and sled, benches, a few
snow piles on the outer snow, the green chestnut cart with its vendor and his
two children outside Fezziwig's Bakery, and a handful of townsfolk. One of
them, the gentleman, strolls round the village on a path that weaves around
the buildings, the cart, benches, trees and townsfolk, and now and then stops to
look at a shop window, the town tree, the chestnut cart or a snow pile. The Star of Bethlehem is the topper on
the town tree (the tree has no star of its own), with a soft halo and a gentle
twinkle. Snow falls, the chimneys smoke, the
windows and lamps glow, and the string lights twinkle.

A new nativity piece joins the village each day from December 10 to 17. On
December 11, Mary and Joseph arrived with their donkey on the outer edge of
the sidewalk in front of The Star & Manger Inn, heading toward its door.
On December 12, the innkeeper stepped onto the inn's doorstep with a lit
lantern and a "No Room" sign, turning them away.
On December 13, two shepherds with their crooks and three sheep
came to keep watch on the outer snow behind the bench outside Fezziwig's Bakery.
On December 14, an angel choir appeared in the sky around the Star of
Bethlehem, singing from open songbooks.
On December 15, the three wise men arrived with their camels and gifts
(gold, frankincense and myrrh) on the outer snow on the bookshop side, and
the info board gained a chip showing the current weather in Thorndale.
On December 16, the stable appeared with an ox and a donkey, and an empty
manger, on the outer snow on the linen shop side.
As the final piece, baby Jesus now lies in the manger of the stable, and
the Star of Bethlehem's warm light falls on the stable.
The browser tab shows a gold Star of Bethlehem favicon.

If your system asks for reduced motion, the spin, the bob, the twinkling, the
snowfall and the smoke all stop (the snow and smoke stay on screen, just
still). The Star of Bethlehem stops twinkling, and the walking gentleman
stands still. You can still drag to look around.

Open the page (see [How to view it on a Mac](#how-to-view-it-on-a-mac) below)
and drag to look around.

![A low-poly Dickens village at dusk on a floating snowy island](preview.png)

## What’s in this folder

| File | What it is |
| --- | --- |
| `blender/build_village.py` | The Blender script that builds the whole village and island. |
| `blender/fonts/` | The sign lettering fonts (Cinzel, IM Fell English, Playfair Display SC, Sancreek, Unifraktur Maguntia, Pinyon Script; all SIL Open Font License). |
| `blender/sign_cinzel_bakery.json` | The "Fezziwig's Bakery" lettering in Cinzel, turned into a mesh ahead of time because Blender's own text fill drops some Cinzel letters. The script loads it, so rebuilding needs only Blender. |
| `village.glb` | The village model the page loads (about 3 MB). |
| `blender/build_island.py`, `blender/build_christmas.py` | The original island and Christmas-prop scripts. `build_village.py` reuses their helpers, so keep all three together. |
| `island.glb`, `christmas.glb` | The original island and props. The page no longer loads them; they are kept for reference. |
| `index.html` | The web page: dusk sky, the card's markup, and the hook-up to Three.js. |
| `card.css` | The frosted-glass countdown card: layout, gold details, the sheen, the phone layout and the no-blur fallback. |
| `fonts/` | Fraunces and Outfit (SIL Open Font License) for the card, as in christmas-countdown. |
| `main.js` | Loads the village, lights it for dusk, adds snow and chimney smoke, spins the view, drives the card's glass reflection, and updates the countdown. |
| `verses.js` | The vacation instant and one exact KJV verse for each day. |
| `netlify.toml` | Tells Netlify this folder is a static site. Nothing here deploys on its own. |
| `preview.png` | A still picture of the scene. |

You do **not** need Blender installed just to look at the island in a browser.
You only need Blender if you want to rebuild or edit the model.

## How the pieces fit together

1. **`blender/build_village.py`** starts from an empty scene and builds
   everything from simple shapes with flat colours, in the same style as the
   original island: the snowy island and its rock, the sidewalk and kerb, the
   six buildings (each with its own roof: a front gable for Toys, a Dutch
   crow-stepped parapet for Books, a pitched roof with a dormer for the Bakery,
   a flat corniced roof for Linen), real lettered signs, wreaths, garlands and
   string lights, the trees, presents, lamp posts, the chestnut cart and the
   people. To keep phones fast it then joins every piece that shares a colour
   into one mesh (set `MERGE_STATIC = False` to keep them separate), and
   exports `village.glb`.

2. **The card** is plain HTML and CSS over the canvas. It shows the
   countdown on four hanging gold-ringed ornaments, today's date, the target
   moment (day of the week, date and time), a row of 17 candles (one per day
   in December, lit up to today) with "sleeps to go" and the percentage of the
   way there, and the day's verse with its reference. It is frosted glass
   (`backdrop-filter` blur over a translucent dusk-blue tint), and a soft
   highlight slides across it as the island turns, glowing in the colour of
   the shop window passing behind (`main.js` sets four CSS variables from the
   camera angle). You can drag the card anywhere with a mouse or a finger; it
   remembers its place, stays inside the window, and a double-click or
   double-tap puts it back. Browsers without `backdrop-filter`, or with
   "reduce transparency" on, get a solid card, and with reduced motion the
   highlight stays still.

3. **Named markers in the model** tell the page where things happen:
   `Smoke_<Shop>_<n>` sits on top of each chimney pot (and the cart's stove
   pipe), and `Glow_<name>` marks each lamp, shop window and the cart, where
   the page adds a warm light. `Look_<thing>` marks the things the walking
   gentleman may stop to look at. `BethlehemStar` is the Star of Bethlehem on top of the town tree, and
   the `Walker*` empties are the gentleman's pivots (body, legs, arms, head). `Cloud1` to `Cloud5` drift in the sky above the village and slowly circle the island. They are placed so their bottoms just peek in along the top edge of the default desktop view.

4. **The web page** loads Three.js from a CDN, then `village.glb`. It lights
   the scene for dusk (a blue sky light, a cool moon that casts the shadows,
   warm point lights at the markers), draws snowfall as soft points, sends
   low-poly smoke puffs up from every chimney, twinkles any material whose
   name starts with `Bulb`, and slowly auto-rotates the view (this pauses
   while you drag). The card reads the clock in America/Toronto.

The shop names, colours, window layouts and positions live in the `SHOPS`
list near the middle of `build_village.py`, so you can tweak a number,
rerun the script, and refresh the page.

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
   cd ~/Sandbox/christmas-countdown-3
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
3. Select `village.glb` in this folder.

You can orbit the island in the 3D Viewport the same way you would any other
model. This is handy if you want to inspect an object’s name or move a tree
by hand, then re-export. For repeatable changes, editing the script is
usually easier.

## How to rebuild the village from the script

In this folder, on a Mac where Blender (4.2 or newer) is in Applications:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --python blender/build_village.py
```

The `-b` flag means “run in the background, no window.” It prints
`Exported …/village.glb` when it is done. Refresh the browser page to see
the new model.

You can also open `blender/build_village.py` in Blender's **Scripting**
workspace and click **Run Script**. It clears the scene first, so it is safe
to run over and over.

## Ideas for what to ask next

- **Let more of the townsfolk walk** slowly round the sidewalk from shop to shop.
- **Carollers** by the town tree, or a horse and carriage.
- **A brighter or darker evening**, or a key to switch between dusk and
  deep night.
- **Sound**: soft carols or the crackle of the chestnut stove, off until you
  tap it.

Smaller tweaks, like “make the bookshop's door green” or “add a fifth lamp,”
are usually a short edit to `SHOPS` or `main()` in `build_village.py`.
