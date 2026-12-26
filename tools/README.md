# Import a playable character

[AutoFit setup](clothing/README.md) enables **Clothes → Import clothing** for regular leads. Open **TattooStudio.html** from the extracted tools folder to layer PNGs on a texture or an imported character’s embedded GLB material.

**The tools for importing a whole character are a download of their own.** They are `character.bin`, `tools/characters` and `tools/prepare_character.py`, and this package has none of them since 0.42.5. Microsoft Defender can delete `character.bin`: it did on 1 of 24 fresh Windows machines, where we handed the file over alone. **Import as character** in F5 needs the optional Python setup and that second download, everything else in F5 works without it. The [page of 0.43.1](https://github.com/Modmee/modmee-character-editor/releases/tag/v0.43.1) says where the tools are. [Their guide](https://github.com/Modmee/modmee-character-editor/blob/v0.43.1/tools/characters/README.md) has the setup, all commands and how to update an older slot with `--refresh-slot`.

# Shared colours in F5

**The tool of this part is not in the package.** `tools/shared_colours.py` is in the source of this version: download **Source code (zip)** at the end of its release page, extract it and run the commands below in that folder.

Save a reusable iris colour profile in **Face**. Set fabric colours with the helper using `--set`. A shared change affects everyone using that texture, including NPCs. **The game loads these textures at startup.** The wheel shows your selection immediately. For a live change on a layered piece use **Clothes → Garment RGB** instead.

Use game build 1.0.2.1, Python 3.12 x64, NumPy 2 and Pillow 12 or newer. The example uses two separate installations. Keep your original game folder untouched. The test installation must have independent copies of the pedestrian texture banks. Never point the test path at your original installation. Back up saves and reserve about 1 GB per changed bank per revision for backups, plus space for staging. No game data comes with Modmee.

From the extracted source folder, create the profile once. Use the plugins folder for the test installation.

```powershell
$plugins = "D:\Test\VISE\plugins"
$original = "D:\Games\Game\data\ttdb\peds"
$test = "D:\Test\Game\data\ttdb\peds"
py -3.12 -IB tools/shared_colours.py init $plugins
```

1. Open F5 on the player. Under **Face → Shared Iris RGB**, choose the map with **Next material** or **Previous material**. The map name identifies a texture, not the character in view. Close Garment RGB, search or the preset picker if open. One-time export requests temporarily take priority.
2. Set the wheel or RGB sliders. **Save shared colours** records all selections in the local profile, including existing fabric settings. Use the wheel's default action to clear a map, then save again.
3. Close the game fully. Run the following command and launch the test installation after it succeeds.

```powershell
py -3.12 -IB tools/shared_colours.py apply $plugins $original $test
```

Repeat after each group of edits. The tool rebuilds from the original banks, checks the installed copies and keeps the previous files under a unique folder next to the test peds folder. It refuses unexpected versions and linked target files. Keep the test installation's modmee_shared.json receipt with those files. To restore the original banks, close the game and run the following command. This keeps your F5 selections for future use.

```powershell
py -3.12 -IB tools/shared_colours.py restore $original $test
```

The initial list covers ten recognised eye maps and one high-visibility vest. For a custom list use repeated options during initial setup, for example `--target lucia --target alternate --target vest --target 0123456789abcdef`. Replace the example key with a known diffuse texture key. You can also supply initial colours with `--set lucia=13A7D5`. The limit is 16 maps. To replace a profile, close the game and move `modmee_shared.tsv` out of the plugins folder before running `init` again. Unknown keys are treated as fabric and can recolour a whole atlas. For masks, supported formats and other limitations see [Export stock colours](#export-stock-colours).

# Export stock colours

**The tool of this part is not in the package.** `tools/stock_colours.py` is in the source of this version: download **Source code (zip)** at the end of its release page, extract it and run the commands below in that folder.

This experimental tool writes **separate copies** of the local pedestrian texture banks for game build 1.0.2.1. A bank is a file containing many textures. Changes to a shared texture can show up on **everyone using it**, including NPCs. The wheels in this mode select colours for export. They cannot preview the new texture in the running game. For live dye on a layered piece use **F5 → Clothes → Garment RGB**.

Use Python 3.12 x64 with NumPy 2 and Pillow 12 or newer. Keep the original banks untouched. Reserve about 1 GB for each affected bank. Run the following from the extracted source folder and substitute your own paths. The output folder must be new and its parent must exist.

```powershell
py -3.12 -m pip install "numpy>=2" "Pillow>=12"
$peds = "D:\Games\Game\data\ttdb\peds"
$plugins = "D:\Games\VISE\plugins"
py -3.12 -IB tools/stock_colours.py $peds D:\Models\MyColours --plugins $plugins --target lucia --target jason --target alternate --target vest
```

1. Leave the command running. Open F5 on the player. Close any open Garment RGB panel, search or preset picker.
2. Open **Face → Stock Iris RGB** or **Character → Stock Texture RGB**. **Character** shows all requested maps together. Choose a map and adjust the wheel or the three RGB sliders. **Default** clears an edit.
3. Choose **Export colours** once for all edits. The command waits up to 15 minutes. Check the terminal for completion. Untouched maps keep their original bytes. Only one stock or imported material session can run at a time.
4. The new folder contains `checksums.json` and the affected files under `data/ttdb/peds`. Check the original SHA-256 against the receipt before trying a copy. Keep the output local because it contains game data. No game data comes with Modmee.

The exporter does not install anything. For a private offline test, close the game and use a separate, independent copy of the matching installation. Keep the original banks from that copy in a backup outside its game directory and put the exported files at the corresponding paths in the copy. Avoid linked or shared game folders. To undo, close the game, move the exports aside and return the backed-up originals. Verify their hashes. **The exported banks have only been tested by offline readback. In-game appearance and load compatibility are unverified.**

## Choose the right map

The short names refer to observed texture maps. They do not track a particular actor. `lucia` and `jason` refer to their usual story eye maps, `alternate` to a different eye map seen on a Lucia preview, and `vest` to a high-visibility garment map. Different outfits or heads may use other maps. Use the actual 16-digit hexadecimal diffuse key when known. The ten recognised eye keys in `tools/stock_colours.py` require exact decoded fingerprints. The tool applies a conservative ring around the resting pupil. It leaves mixed edge blocks untouched, including at lower detail levels. Animation and lighting can affect the result.

For other keys the tool treats the selected map as fabric. Use a known colour map only. To preserve a logo or trim, provide a grayscale PNG of the same size using `--mask KEY=mask.png`. White selects the area. Without a mask, the entire visible map is eligible. The tool accepts supported power-of-two BC1, BC3 and BC7 sRGB maps up to 4096 pixels per side with the recognised tiled layout and zlib streams. It skips channel-rotated BC7 blocks and partially transparent boundaries with invisible pixels. A piece with neither a dye layer nor a supported colour map cannot be recoloured this way.

For direct export without opening F5 use a new folder for each combination. Start from the original banks and request all desired edits together.

```powershell
py -3.12 -IB tools/stock_colours.py $peds D:\Models\Teal --set lucia=13A7D5 --set jason=12BB73 --set vest=7435DE
```

The tool decodes every edited mip level, checks protected pixels and transparency, and compares the remaining streams with the originals. The receipt records requested colours, decoded medians and changed pixel counts. Compression can move the final colour away from the requested RGB value.

# Check the editor offline

These checks are for work on the source. The package has neither this tool nor the tests. Run them from the root of the source with Python 3 and a C++20 compiler. The Linux tests use Clang and its AddressSanitizer and UndefinedBehaviorSanitizer runtimes.

```sh
python3 tools/check_editor.py
python3 tools/check_editor.py wheel palettes
```

The first command runs the most important checks, among them wardrobe changes, previews, colours, NPC isolation, pose freeze, copy modes, body restoration, Skin Match and sliders. It exits with a failure if any check fails. Use `-j 1` to run them sequentially.

The wheel replay checks equipped pieces, variants and character identity for both protagonists with male and female looks. It covers immediate and delayed outfit changes, missed callbacks and conditions that should leave the request to the game. The tests simulate the game's responses. Check actual animation, clipping and timing in the game before shipping.

# Edit imported materials

Use Python 3.10 or newer. Textured models need NumPy and Pillow. Start with a GLB 2.0 file containing embedded resources and explicit materials. List the material indices and their initial colour factors with this command.

```sh
python tools/material_colours.py outfit.glb
```

For F5, start the game with Modmee. Point the command at the plugins folder that Modmee runs from. Choose a new output filename.

```sh
python tools/material_colours.py outfit.glb edited.glb --plugins "path/to/plugins"
```

1. Leave the tool running. Open **F5 → Character → Imported materials** within 15 minutes.
2. Choose a material using **Next material** or **Previous material**. Adjust the wheel or the 0–255 RGB sliders. The swatch previews your colour. **Default** on the wheel discards the edit for that material.
3. Repeat for other materials, then choose **Export colours**. The tool writes the new GLB and leaves your source intact. Check the tool's output before importing the copy. The editor does not replace the current player or modify game textures.

The tool exchanges a short list of material names and colours with F5. One session can edit up to 96 materials. If a previous session was interrupted, close it and move any leftover `modmee_materials.tsv` out of the plugins folder before starting another.

You can also edit the GLB directly without the game. These examples assume the listed material indices match your file.

```sh
python tools/material_colours.py outfit.glb new-outfit.glb --set 3=7794D8 --set 4=E86507
python tools/material_colours.py head.glb new-eyes.glb --set 1=36B9DE --mask 1=iris.png
```

Solid materials use the selected sRGB colour. For an embedded PNG or JPEG up to 4096 × 4096, the tool makes a new base map for the edited material, centres its brightness variation on the chosen colour and preserves alpha. Other materials using the original texture keep their original map. Lighting, vertex colours and other maps can affect the final appearance.

Every surface using one material changes together. For an iris or garment sharing an atlas, pass `--mask INDEX=FILE.png` with either mode and edit that material. Use a grayscale PNG the same size as the base map. Values of 128 and above select the area to colour. Leave the pupils and eye whites black in an iris mask. The tool cannot infer these boundaries from a model name.

### Several colours on one texture

Give each region on a shared base map a name and its own grayscale mask. For example, if material 0 covers the whole character, this gives F5 three separate selections.

```sh
python tools/material_colours.py model.glb edited.glb --plugins "path/to/plugins" --region 0:Iris=eyes.png --region 0:Shirt=shirt.png --region 0:Denim=jeans.png
```

Use **Next material** to move between the regions. Only the regions you edit are dyed. Masks for edited regions must not overlap on visible pixels. A region replaces the whole-material choice for that index. All other materials remain selectable. To use the command line, replace `--plugins "path/to/plugins"` with one or more choices such as `--set 0:Iris=20BAEB --set 0:Shirt=43AD4D`.

To replace an existing base map with your own PNG or JPEG, run the following command. The copy keeps the material's UV coordinates and sampler. The new image supplies its own alpha and RGB, with the original material opacity retained. Use a matching UV layout. Each image must be at most 32 MiB and 4096 pixels per side. When combined with regions, masks must match the new image dimensions.

```sh
python tools/material_colours.py model.glb new-texture.glb --texture 0=custom.png
```

# Prepare a character for offline fitting

This command belongs to the tools for importing a whole character. See [their guide](https://github.com/Modmee/modmee-character-editor/blob/v0.43.1/tools/characters/README.md#prepare-a-character-for-offline-fitting).
