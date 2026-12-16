# Forest visitors

These files accompany the offline KAE importer demo. The JSON files next to each model record the source, author, license and SHA-256 of the exact binary. The authors do not endorse this project.

| File | Creator and source | License |
|---|---|---|
| mage.glb | Kay Lousberg, [KayKit Adventurers](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/blob/main/addons/kaykit_character_pack_adventures/Characters/gltf/Mage.glb) | [CC0 1.0](https://kaylousberg.itch.io/kaykit-adventurers) |
| rogue.glb | Kay Lousberg, [KayKit Adventurers](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/blob/main/addons/kaykit_character_pack_adventures/Characters/gltf/Rogue.glb) | [CC0 1.0](https://kaylousberg.itch.io/kaykit-adventurers) |
| cow.glb | Quaternius, [Ultimate Animated Animal Pack](https://quaternius.com/packs/ultimateanimatedanimals.html), [GLB conversion from the showcase](https://github.com/trebeljahr/quaternius-showcase/blob/main/public/glb/animals_pack/Cow.glb) | [CC0 1.0](https://github.com/trebeljahr/quaternius-showcase/blob/main/LICENSES.md) |
| pine.fbx | Original KAE example made from four geometric solids in Blender | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |

The meadow demo uses a static pose, selects visible accessory meshes and approximates the embedded color atlas with triangle colors. The upstream files remain unchanged.

The festival demo plays the embedded Cheer and Eating actions and transfers the Mage rotations to Rogue. It uses the models under the same CC0 terms listed above.

The voice audition uses the eSpeak NG vi recording in ball-vi.wav and a new vi-vn-x-south recording in turn-vi.wav. Both use 162 words per minute. Their timed phonemes come from examples/speech.py --phonemes. The profiles are original pitch and tempo settings. The dialogue demo reuses bells.wav and ding.wav from the existing example.
