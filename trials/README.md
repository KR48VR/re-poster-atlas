# Trials: pulling other kinds of picture apart

These are the steps used in December 2026 to try the Poster Atlas idea on things that are not posters:
two photographs, one film shot and one painted handscroll. They are kept so a new project can copy them.

They are trial code. They are not part of the Poster Atlas site and the site's build does not use them.
Each one was written to answer a question quickly, and several hold numbers tuned to one picture.

## What was learned

Pulling apart what a thing was really made from works. Cutting out the things in a picture does not.

| Tried on | Worked | Did not work |
|---|---|---|
| A handscroll (bridge scene) | Silk, ink line and colour as three sheets. Red seals lifted off a page of notes. The scroll as scenes in order. | Cut-outs of buildings, bridge, boats and people: scraps. |
| A film shot (4.6 seconds, still camera) | Frames laid out in time. The empty set, plus the moving shadow at each moment. | Depth: the tool read a shadow as a solid body. |
| A colour photograph | Colour families (after the dark is set aside). Subject cut-outs came out clean. | Depth slices cut across things. |
| A black-and-white photograph | Depth was accurate. | Every way gave fragments. Subject cut-outs took five tries. |

## The steps

| File | What it does |
|---|---|
| `photo_depth.py` | Estimates how far away each part of a picture is. |
| `photo_cut.py` | Cuts a picture into subjects from a few pointed-at spots (see `spots/`). |
| `photo_plates.py` | Builds trial plates inside a private copy of the built site, in any of the ways: light, depth, subject, colour, frames, motion (see `plates/`). |
| `photo_shots.js` | Photographs trial plates pulled apart, in the real Poster Atlas view. |
| `film_motion.py` | From the frames of one locked-off shot: the empty set, and what moved at chosen moments. |
| `scroll_layers.py` | Takes a painting apart by how it was made: paper, writing and seals, or silk, colour and ink line. |
| `scroll_people.py` | Finds small figures in a crowded painting without pointing at each one. |

`spots/` holds the spots pointed at for each picture. `plates/` holds the settings for each set of trial plates.
The folder names inside them (`work/...`) are examples. Point them at wherever the pictures are kept.

## Running them

They need Python with Pillow, numpy and onnxruntime, Node with Playwright, and ffmpeg for film.
Run Python with `-I`, and keep downloaded pictures in a folder of their own, apart from these scripts.

```bash
node build.mjs
cp -r dist /somewhere/site
python3 -I trials/photo_depth.py picture.jpg depth.onnx depth.npy depth-preview.png
python3 -I trials/photo_cut.py picture.jpg sam_enc.onnx sam_dec.onnx trials/spots/colour-photo.json subjects.npz subjects-preview.png
python3 -I trials/photo_plates.py trials/plates/colour-photo.json /somewhere/site .
python3 -I -m http.server 8773 --bind 127.0.0.1 --directory /somewhere/site
node trials/photo_shots.js /somewhere/shots c-subject c-depth c-colour
```

## The models

Both came from Hugging Face as ready-made ONNX files. They are not stored here.

| Used for | Model | Files |
|---|---|---|
| Depth | `onnx-community/depth-anything-v2-small` | `onnx/model.onnx` (99 MB) |
| Cut-outs | `Xenova/sam-vit-base` | `onnx/vision_encoder.onnx` (359 MB), `onnx/prompt_encoder_mask_decoder.onnx` (17 MB) |

A smaller cut-out model, `Xenova/slimsam-77-uniform`, was tried first. It left ragged patches where people touch.

## The pictures

None are stored here. All were free to use.

| Picture | Where from |
|---|---|
| Migrant Mother, Dorothea Lange, 1936 | Library of Congress, FSA/OWI. Public domain. |
| Operating a hand drill at Vultee-Nashville, Alfred T. Palmer, 1943 | Library of Congress, `fsac.1a35371`. No known restrictions. |
| Nosferatu, 1922, the shadow on the stairs | Internet Archive item `Nosferatu1922`, from 5211 to 5216 seconds. |
| Going Upriver on the Qingming Festival, Qing dynasty | The Metropolitan Museum of Art, object 51284 (11.170). Open Access. |

The scroll is a later painting of the Qingming subject. It is not Zhang Zeduan's original.

## Traps met

- The cut-out model runs out of memory if asked about hundreds of spots at once. `scroll_people.py` asks about 24 at a time.
- Pillow's blur filters refuse decimal-valued images. The scripts blur with numpy or by shrinking and enlarging.
- Old film weaves in the gate and flickers. `film_motion.py` steadies each frame against a still part of the set first. Its regions are set for the Nosferatu shot.
- Old silk mutes everything. `scroll_layers.py` takes its cut-offs from the picture itself.
- The depth model can be fooled by shadows.
- Wikimedia Commons limits automated requests. Ask rarely and identify the client.
