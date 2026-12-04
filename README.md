# Semaglutide Quest

An 8/16-bit adventure game, written in Python (pygame), about how semaglutide
(the drug in Ozempic and Wegovy) works. Biology Final Project by Derrick,
Nelson, Avaneesh and Yatharth.

You play **Glip**, a GLP-1 hormone, through four worlds, one per presenter:

| World | Guide | Gameplay | Topic |
| --- | --- | --- | --- |
| 1. Membrane Mesa | Derrick | Platformer, then a docking puzzle | GLP-1 receptor binding (Zhang et al., 2017) |
| 2. Cell City | Nelson | Shooter: zap ATP into cAMP, dodge PDE "Pips"; then the beta cell and the brain | Cell signaling (Secher et al., 2014) |
| 3. Blood River | Avaneesh | Runner: dodge DPP-4 "Snips", build semaglutide in the Mod Lab, beat King Snip | Molecular engineering (Lau et al., 2015) |
| 4. Trial Tower | Yatharth | Guess the STEP 1 results, then Fact-or-Fib doors | Clinical outcomes (Wilding et al., 2021) |

Characters: Glip (GLP-1), Snip and King Snip (DPP-4), Al (albumin),
Gus (the Gs protein), the Pips (PDE enzymes), and the four guides.

**Controls:** arrow keys or WASD to move, Space/Z to jump or fire, Enter to
talk and choose, M to mute. The mouse also works for menus, aiming and guessing.

## Play on your computer

```bash
cd game
pip install -r requirements.txt
python main.py
```

## Deploy to Vercel

The web version is the same Python code, compiled for the browser with
[pygbag](https://pypi.org/project/pygbag/) (Python running on WebAssembly).
Its runtime loads from pygame-web.github.io when the page opens.

**Option A: let Vercel build it.** Push this folder to GitHub and import it in
Vercel. `vercel.json` installs pygbag, runs the build, and serves
`game/build/web`. No settings to change.

**Option B: build on your computer, upload the result.**

```bash
pip install pygbag==0.9.3
python -m pygbag --build game
npx vercel deploy game/build/web --prod
```

Test the web build locally first with `python -m pygbag game`, then open
http://localhost:8000.

## Files

- `game/main.py`: engine, dialog system, all scenes and worlds
- `game/art.py`: palette and every sprite, drawn in code (no image files)
- `vercel.json`: Vercel build settings
- `web-classic/index.html`: the earlier one-page HTML version
