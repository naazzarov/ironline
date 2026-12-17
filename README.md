# Ironline

A fullscreen 2D arcade tank shooter made with Python and Pygame Zero. Clear two industrial arenas, collect field modules, and defeat **Atlas** in the Foundry Core.

## Play

Clone the repository or download it from GitHub using **Code → Download ZIP** and extract it.

On macOS, open **Play Ironline.command** in Finder or run it from the game folder in Terminal. The launcher creates a virtual environment and installs the dependencies on first run.

```bash
./"Play Ironline.command"
```

To run the game directly, use Python 3.10–3.13. Open a terminal in the game folder and run:

```bash
python -m pip install -r requirements.txt
python game.py
```

Use `python3` if that is the name of your Python executable. The first setup needs an internet connection.

Choose **Start campaign**, read the Freight Yard briefing, then select **Deploy**. The arena starts when you deploy. The firing prompt appears until you fire your first shot.

## Controls

| Input | Action |
| --- | --- |
| WASD or arrow keys | Drive |
| Mouse | Aim the turret independently |
| Hold left click | Fire |
| Space | Brief boost with protection during the burst |
| Escape | Pause or resume |
| Enter | Start the campaign, deploy, continue, or retry |
| E | Install nearby salvage after clearing Relay Station |
| R | Retry the current arena from pause or defeat |
| M | Mute or restore the game audio |
| F or F11 | Switch between fullscreen and windowed |

## Campaign

1. **Freight Yard** is a sunlit rail yard. An amber signal warns you before the train crosses. On its first pass, the train drops a gold crate beside the tracks. Drive over it before the next crossing to activate **Overcharge** and fire 60% faster for eight seconds. Overcharge stacks with the Quick Loader.
2. **Relay Station** is a blue-lit communications platform. Bank a shell off a wall or solid cover to break the Mirror Guard's shield and stun it. If a clear wall shot is available, aim at the **BANK HERE** marker.
3. **Foundry Core** is a fight against Atlas. Its attacks get faster as it takes damage, and it deploys a shield in phase two.

Clear every enemy tank to advance. When an arena is secure, you can collect any remaining modules before choosing **Next level**. Armor refills at the start of the next arena. Retry keeps the upgrades you brought in from earlier levels.

Drive over a pickup to collect it:

- **Quick Loader** in Freight Yard fires 33% faster.
- **Armor Plating** and **Pulse Core** in Relay Station raise the armor cap to 135 and add 1 damage per shot, respectively.
- **Field Repair** restores up to 30 armor if you're damaged.

After clearing Relay Station, drive to a salvage module and press **E** to install it. You can take one into Foundry Core. **Boost Decoy** leaves a decoy that draws fire when you boost. **Double Ricochet** gives each shell a second bounce.

Installed modules carry into later levels. Your shells bounce off solid cover or the outer wall. A bank shot deals an extra point of damage. The crates marked with an X break after repeated hits.

## Source and art

- `battle.py` implements level progression, tank movement, cover, projectile impacts, enemy behavior, and boss patterns.
- `visuals.py` renders the arenas and composes each tank from a rotating hull and independent turret.
- `game.py` wires Pygame Zero's input, update, and draw hooks to the campaign and synthesized sound effects.
- The fictional tanks, title illustration, and terrain textures were created for Ironline with the built-in ImageGen tool. The Freight Yard artwork depicts warm concrete, rust, and dusty aggregate from directly overhead. The Relay Station artwork depicts indigo steel panels with recessed blue lighting in the same overhead view.
- The audio uses original synthesized sound effects and title ambience. The welcome line was rendered with the macOS Daniel speech voice and is packaged as an audio file.
