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
| R | Retry the current arena from pause or defeat |
| M | Toggle sounds |
| F or F11 | Switch between fullscreen and windowed |

## Campaign

1. **Freight Yard** introduces scouts and armored cover.
2. **Relay Station** adds tougher guards, long-range sentries, and destructible crates.
3. **Foundry Core** is a fight against Atlas. The boss warns you before firing, and its spread and timing change as it takes damage.

Clear every enemy tank to advance. When an arena is secure, you can collect any remaining modules before choosing **Next level**. Armor refills at the start of the next arena. Retry keeps the upgrades you brought in from earlier levels.

Drive over a pickup to collect it:

- **Quick Loader** in Freight Yard fires 33% faster.
- **Armor Plating** and **Pulse Core** in Relay Station raise the armor cap to 135 and add 1 damage per shot, respectively.
- **Field Repair** restores up to 30 armor if you're damaged.

Installed modules carry into later levels. Your shells bounce once off solid cover or the outer wall. A bank shot deals an extra point of damage. The crates marked with an X break after repeated hits.

## Source and art

- `battle.py` implements level progression, tank movement, cover, projectile impacts, enemy behavior, and boss patterns.
- `visuals.py` renders the arenas and composes each tank from a rotating hull and independent turret.
- `game.py` wires Pygame Zero's input, update, and draw hooks to the campaign and synthesized sound effects.
- The fictional tank atlas at `assets/vehicles.png`, title illustration at `assets/cover.jpg`, and terrain textures at `assets/yard.jpg`, `assets/relay.jpg`, and `assets/foundry.jpg` were created for Ironline with the built-in ImageGen tool.
