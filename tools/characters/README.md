# Import a playable character

These are the tools for importing a whole character. They are a download of their own since 0.42.5. **Import as character** in F5 needs the optional Python setup and this second download, everything else in F5 works without it. A character that you already imported keeps working: it has a module of its own.

**Why a download of its own.** Microsoft Defender can delete `character.bin`, the module that runs an imported character in the game. It did so on 1 of 24 fresh Windows machines, where we handed the file over alone, and called it `Trojan:Win32/Wacatac.B!ml`. We do not know why. The file is built from `source/src/plugin.cpp`, as the target `character` in [CMakeLists.txt](https://github.com/Modmee/modmee-character-editor/blob/v0.43.1/source/CMakeLists.txt). The import puts a copy of it into `plugins` for each character, named `modmee_character_N.asi`, so a scanner can name that copy as well.

**If your scanner names it,** leave the scanner on and do not force the file. You cannot import whole characters then, and a character whose copy is gone does not load. Please write us the path and the name that the scanner shows: [#116](https://github.com/Modmee/modmee-character-editor/issues/116).

This experimental importer fits a whole model to the FR1 skeleton and builds a separate texture pack for it. Start as Lucia or Jason on game build 1.0.2.1 with VISE hooks, natives and script ticks available. Leave any earlier test importer out of this installation. Save a backup before testing. Use only your own trusted files.

## Set up

1. Install Modmee 0.43.1 with its own setup.
2. Unpack the whole download of the character tools into a new folder of its own, for example `D:\ModmeeCharacterTools`. Nothing has to be copied into the game or the VISE folder: the tools take the `character.bin` of their own folder. Only when there is none do they take the one that an older Modmee left in `plugins\modmee_core`.
3. Install 64-bit Python 3.12. Then give the tools a Python environment of their own with NumPy, SciPy and Pillow. Packages in your user folder do not count, and that is where `pip` puts them when it may not write into Python's own folder. Run these commands in PowerShell, in the folder of the character tools, with your own paths. In a new PowerShell window set the three names again.

```powershell
py -3.12 -m venv D:\ModmeePython
$python = "D:\ModmeePython\Scripts\python.exe"
& $python -m pip install "numpy>=2" "scipy>=1.13" "Pillow>=12"
$plugins = "D:\Games\VISE\plugins"
$rig = "$plugins\modmee_garments\reference"
```

4. The tools need six files of your own game, version 1.0.2.1. Modmee reads them out of the game for you, once: in F5 open **Clothes → Custom clothing → Game files** and choose **Read them with my vicerpf.exe**. It needs vicerpf 0.2.1 or newer from [github.com/0x000NULL/vicerpf](https://github.com/0x000NULL/vicerpf). The six files are then in `plugins\modmee_garments\reference`, the folder that `$rig` names above. A folder of your own works too: raw system and graphics blocks concatenated without an RSC8 header, under these names. The importer checks the SHA-256 values in [autofit.py](gta6imp/autofit.py) before using them. No game files, reference meshes, models or extraction tools are distributed here.

```text
feet_fr1_000_nude_cull+hi.zdd
hand_fr1_000_nude_cull+hi.zdd
player_story000_00_head_fr1_lat_000_m+hi.zdd
giletlifevest_mr1_000_regular_c_full_ws20.zdd
giletlifevest_mr1_000_regular_c_full_ws20+hi.zdd
giletlifevest_mr1_000_regular_c_full_ws20+lo.zdd
```

5. For **Import as character** in F5, set these user environment variables to full paths and start the launcher again. The commands below need none of them. When one of them is wrong, F5 says which.

```powershell
[Environment]::SetEnvironmentVariable("MODMEE_MODEL_PYTHON", $python, "User")
[Environment]::SetEnvironmentVariable("MODMEE_CHARACTER_PACK", "$pwd\tools\characters\pack.py", "User")
```

| Variable | Value |
| --- | --- |
| `MODMEE_MODEL_PYTHON` | the `python.exe` with NumPy, SciPy and Pillow, for example `D:\ModmeePython\Scripts\python.exe` |
| `MODMEE_CHARACTER_PACK` | `tools\characters\pack.py` in the folder of the character tools, for example `D:\ModmeeCharacterTools\tools\characters\pack.py` |
| `MODMEE_FR1_RIG` | only for a folder of your own with the six files. Without it F5 takes `plugins\modmee_garments\reference`. An older Modmee needs it: enter that folder |

If `MODMEE_CHARACTER_PACK` still names the `pack.py` of an older Modmee, that one goes on working with the `character.bin` which setup leaves in your game. The **Playable characters** section of `GARMENT-STUDIO.md` in the main download describes the page in F5.

## If a message stops the import

**Missing character catalogue (modmee_people.txt).** Before the tools write anything they look the model's name up in the mod's list of the game's people. Setup puts that list into the plugins folder, beside `modmee.asi`. Since 0.42.9 the tools bring a copy of their own (`tools\characters\modmee_people.txt`) and take it when there is none, so this message should no longer come. With older tools run the setup of Modmee again. By hand: the file lies in `payload\editor\plugins` of the main download, copy it beside `modmee.asi` ([#145](https://github.com/Modmee/modmee-character-editor/issues/145)).

## Fingers that bend

New in 0.42.9: the import puts the fingers of the model on the game's own finger joints, so the hand closes around a gun and opens again. A character that you imported with older tools keeps its flat, stiff hands until you import it again:

1. Download the character tools of 0.42.9 or newer and unpack them into a new folder. Set `MODMEE_CHARACTER_PACK` to the `pack.py` in it (step 5 above) and start the launcher again.
2. In the game open **F5 → Models → Your imported characters**, pick the character and press **Remove** twice. It moves to `plugins\modmee_characters\removed`, nothing is deleted. If F5 says that the slot frees at the next game start, start the game again now.
3. Import the same model file again with **Import as character**. Its fit, which you had set in F5, starts from the beginning.

The import finds the fingers by their joints, or by the shape of the hand when the file has none. We saw the first way in the game; the second one was tested without the game only. A hand whose fingers it cannot find for certain stays as before: a mitten, fingers without a gap between them, the big paws of a mascot, or a file that is already on the game's skeleton. When this step breaks on a model, the import goes on without it, new in 0.43.0: a line that begins with "Fingers left on the hand" says why, and after an import from F5 `CREDIT.json` in the folder of the character says it too. `imported_fingers=0` in `modmee.ini` imports without it.

## Fit and play

If your model uses a different name for a joint, add an explicit mapping such as `--joint root=Hips` when that joint is the pelvis. Repeat for other joints. See `pack.py --help` for target names. You can also test a replacement texture without installing a slot using `--check --texture 2=shirt.png`.


Use a rigged humanoid GLB, glTF with local resources, or compatible VRM. Keep the mesh under 65,536 usable triangles and within the vertex budget. Use opaque base colours and textures. Transparent hair, unsupported shaders, unusual joint names, poses or texture layouts can fail or need changes in the source model. For a neutral, unskinned mesh try `--static`. All playable imports use the same FR1 profile.

```powershell
& $python -IB tools/characters/pack.py hero.glb --rig $rig --check
& $python -IB tools/characters/pack.py hero.glb --rig $rig --plugins $plugins
```

The first command verifies the fit, mesh readback and texture pack in a temporary folder. The second installs a fresh numbered slot. In free roam as Lucia or Jason, open **F5 → Character → Imported characters**, pick an entry, then choose **Play as [name]**. Stay still and keep the game in focus during both camera views. Use **Cancel** or Esc to cancel. After loading the regular F5 controls open on **Body**.

- **Body** includes height, weight, fat and muscle. Adjust a region in its own tab. Overall fat and muscle set all corresponding regions together and display their average. **Proportions** includes independent left and right adjustments. **Fit** adds torso depth, shoulder width, arm length and seven rig adjustments. Missing bones are dimmed.
- **Face** uses the model’s landmarks for local edits. This requires compatible geometry and orientation. Iris size, pupil size and the three teeth sliders require dedicated geometry with separate materials named `Iris`, `Pupil` or `Teeth`. Side names such as `Iris.L` and `Teeth upper` work. A single painted texture does not contain that geometry. Native skin effects are unavailable on imports. Face edits and changes to the body can also move attached clothing, hair and accessories. Check for distortion. The editor refuses unverified meshes.
- **Clothes → Game wardrobe** previews game items on the visual copy. Clear them with **Remove game layers**. These items are temporary and can clip through the imported outfit. The [multi-material experiment](MATERIALS.md) runs offline only.
- Drag or use the arrows to adjust a slider. Right-click or press Delete to reset it. On first use the editor reads the active lead’s body values. **Use Lucia body** or **Use Jason body** copies height, fat, muscle and proportions again, keeping your face, weight, depth and rig settings. Mesh edits use the original positions with displacement limited by the packed bounds.
- **Character → Save fit** stores `body-lucia-v2.txt` or `body-jason-v2.txt` in the slot with a manifest fingerprint. Each model and lead has a separate fit. Press F5 or Esc to play with the model active, then F5 to resume editing. **Character → Return to Lucia** or **Return to Jason** ends the session. A replacement model needs its own fit.
- Refresh existing numbered modules for 0.38.0 retries and Jason support. Close the game and run `& $python -IB tools/characters/pack.py --plugins $plugins --refresh-slot 0` for slot 0, substituting the installed slot number. This backs up the module and keeps the existing mesh and texture files.

If a save or a nearby outfit change interrupts a preview, wait for the checks to finish. After the preview is safely removed, the editor can retry the same character once. **Retry [name]** keeps that selection for a manual retry. **Unavailable** means the editor could not confirm that it is safe to continue with that character. You can still choose another ready character. Check `modmee.log` in the plugin folder and the slot folder. The module declines unsupported game versions and waits through saves and transitions.

Each installation writes a numbered folder under `plugins/modmee_characters` and a matching `plugins/modmee_character_N.asi`. Choose a name in **Imported characters** to select an installed character, or select one with `& $python -IB tools/characters/pack.py --plugins $plugins --select 0`. Up to eight slots can coexist. To free one, open **F5 → Models → Your imported characters**, pick it and press **Remove** twice (the Character page list has the same Remove). Both files move to `plugins/modmee_characters/removed/<stamp>-slotN`; a slot the game has loaded frees at the next game start. By hand: close the game and move both the numbered folder and its matching module to a backup outside the plugins folder. Keep each slot intact while the game is running. The model and textures can stay resident for the session.

## Fit clothing and accessories

Begin with `--check`. These examples use local files and leave the installation unchanged.

```powershell
& $python -IB tools/characters/pack.py hero.glb --rig $rig --check --fit-clothing jacket.glb --accessory Head=cap.glb --overlay 0=patch.png
& $python -IB tools/characters/pack.py hero.glb --rig $rig --check --fit-native 3056,0=vest.zdd --native-texture 0=vest.png
```

- Use `--clothing` for a piece already aligned with the model in its rest pose. A rigged piece must share the skeleton. Static clothing inherits weights from nearby triangles. Use `--fit-clothing` for an aligned static piece or to map another compatible humanoid rig onto this one. Large differences in pose and proportions need manual preparation.
- Use `--accessory Hand_R=watch.glb` for a static attachment. Put its origin on the attachment point in the base model’s units and orientation. Run `--help` for joint names.
- `--fit-native` takes the decoded virtual block size in bytes, a zero-based geometry number and the path to one local decoded ZDD in game bind space. The numbers in the example apply only to that example file. Supply the correct metadata for each item. This tool does not open game archives. Supply an optional opaque base PNG with `--native-texture` or the item uses grey. For rigid pieces use e.g. `--native-anchor 0=Head` to pin the first native item to its joint. Only compatible body-space meshes are supported.
- Use `--overlay INDEX=ART.png` for a same-size RGBA overlay on an existing base material. Repeat for up to sixteen overlays. The finished atlas is opaque.
- For independent garment edits run the updated converter with your clothing layers. It writes `regions.bin` next to the meshes when it can identify separate editable surfaces. Refreshing an old slot module alone does not create this map. Use **Play as [name] → Clothes** to set how much the layers follow body edits, adjust six overall fit regions and edit six offsets per garment. Only sliders that overlap a garment can move it. The original unedited positions return on reset. A mismatched map leaves only the standard geometry controls available.
- Up to eight pieces share the character’s vertex, triangle and atlas budgets. Aligned pieces are processed first, then decoded items, fitted custom garments and rigid accessories. Fitting checks crossings against the model and earlier layers, and keeps the lowest crossing count among the tested adjustments. Rigid attachments retain their binding. A nonzero count means some surfaces intersect. Even zero crossings cannot guarantee a fit during movement.
- `--smooth-weights` optionally softens sharp weight changes along short connected edges. Check movement before keeping a repair.

After checking the fit, close the game. Replace `--check` with `--plugins $plugins` for a fresh installation. To reuse an existing number, first upgrade the module if needed, then specify `--replace-slot N`. The original directory stays in a separate backup under `modmee_characters`. Replacements are selected only after verification. Do not launch the game during these operations.

```powershell
& $python -IB tools/characters/pack.py --plugins $plugins --refresh-slot 2
& $python -IB tools/characters/pack.py hero.glb --rig $rig --fit-clothing jacket.glb --plugins $plugins --replace-slot 2
```

F5 fit edits reuse the active model. Changing meshes, attachments or the baked atlas requires conversion and a new game session.

## Change colours and textures

To edit an existing model, use its source file again. Imports use a new slot by default. The following commands illustrate different ways to edit it. Replace the indices with the ones in your model.

```powershell
& $python tools/material_colours.py hero.glb
& $python -IB tools/characters/pack.py hero.glb --rig $rig --plugins $plugins --set 1=4C73ED --set 4=0B1220
& $python -IB tools/characters/pack.py hero.glb --rig $rig --plugins $plugins --texture 2=shirt.png
& $python -IB tools/characters/pack.py hero.glb --rig $rig --plugins $plugins --edit hero-edited.glb --region 2:Shirt=shirt-mask.png --region 3:Iris=iris-mask.png
```

The last command waits for **F5 → Character → Imported materials**. Use the wheel or RGB sliders and choose **Export colours**. A region or material named **Iris** or **Irises** is also accessible under **Face**. The command writes a new GLB and fits it automatically. The original file stays intact. Use **Play as [name]** to see the result after conversion. This works on imported textures only.

New imports share identical colour sources and allocate larger tiles according to surface area and texture resolution. For a full replacement use `--atlas diffuse.png` with the exact layout of the slot's baked atlas. Add `--legacy-layout` for atlases painted on the previous fixed grid. The atlas is stored at 2048² with BC1 compression, including when the supplied PNG is 4096². Small features can lose detail.

The importer uses fitted mesh normals, preserves matching smoothing groups across UV seams and suppresses the carrier garment's bump and wrinkle detail. All surfaces still share one shader with reduced specular strength. Source normal, metallic and roughness maps and unlit effects are not imported.

# Prepare a character for offline fitting

This experimental command makes a new rest-pose GLB for a single humanoid. It supports embedded GLB 2.0 files with one scene, one skeleton and unique joints named Head and Chest. It was tested with the Mage and Knight from [Kay Lousberg's CC0 Adventurers pack](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0).

Use Python 3 with NumPy and SciPy installed. Choose an output filename that does not exist.

```sh
python tools/prepare_character.py Mage.glb Mage-rest.glb
```

- If the head connects directly to the chest and the rig has no neck, the tool splits that segment to add a neck. It keeps the existing bind pose and joint indices.
- It binds rigid meshes attached directly to Head or Chest, such as hats, helmets and capes. Accessories attached to HandSlot.L and HandSlot.R are left out of the scene. Check the printed list of changes.
- The prepared copy omits animations. Keep the original for animation work. The tool refuses to overwrite files and does not access the game.

This step prepares geometry only. The result still needs fitting, motion checks and an in-game importer. F5's character import accepts saved character text files. It cannot load the GLB.
