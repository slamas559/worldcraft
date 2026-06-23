"""
asset_loader.py
───────────────
Responsible for a single job: walk the assets/ directory tree and load every
.png into a Texture object exactly once.  The result is a nested dict:

    {
        "grass":  {"grass_top": <Texture>, "grass_side": <Texture>, ...},
        "brick":  {"brick_01":  <Texture>, ...},
        "wood":   {...},
        ...
    }

Dropping a new folder into assets/ (e.g. assets/sand/) with .png files inside
is enough – no other code needs to change.
"""

import os
from pathlib import Path
from ursina import Texture, load_texture


class AssetLoader:
    """
    Scans ``assets_root`` for sub-folders, then loads every ``.png`` inside
    each sub-folder as an Ursina ``Texture``.  Textures are cached in
    ``self.textures`` and never reloaded.
    """

    def __init__(self, assets_root: str = "assets"):
        self.assets_root = Path(assets_root)
        # { category: { texture_name: Texture } }
        self.textures: dict[str, dict[str, Texture]] = {}
        self._loaded = False

    # ── Public API ─────────────────────────────────────────────────────────────

    def scan_and_load(self) -> None:
        """Walk the assets directory and load every .png file found."""
        if self._loaded:
            return  # idempotent – safe to call twice

        if not self.assets_root.exists():
            print(f"[AssetLoader] WARNING: assets root '{self.assets_root}' not found.")
            print("[AssetLoader] Creating placeholder structure...")
            self._create_placeholder_structure()

        for category_dir in sorted(self.assets_root.iterdir()):
            if not category_dir.is_dir():
                continue

            category = category_dir.name
            self.textures[category] = {}

            png_files = sorted(category_dir.glob("*.png"))
            if not png_files:
                print(f"[AssetLoader] '{category}' folder is empty – skipping.")
                continue

            for png_path in png_files:
                texture_name = png_path.stem          # filename without .png
                try:
                    tex = load_texture(str(png_path))
                    self.textures[category][texture_name] = tex
                    print(f"[AssetLoader] Loaded  {category}/{texture_name}")
                except Exception as exc:
                    print(f"[AssetLoader] FAILED  {png_path}: {exc}")

        self._loaded = True
        total = sum(len(v) for v in self.textures.values())
        print(f"[AssetLoader] Done – {total} texture(s) across "
              f"{len(self.textures)} category/ies.")

    def get_texture(self, category: str, name: str) -> "Texture | None":
        """Return a cached Texture or None if not found."""
        return self.textures.get(category, {}).get(name)

    def first_texture(self, category: str) -> "Texture | None":
        """Return the first texture in a category (useful for default block)."""
        cat = self.textures.get(category, {})
        return next(iter(cat.values()), None) if cat else None

    def default_texture(self) -> "Texture | None":
        """Return the very first available texture across all categories."""
        for cat in self.textures.values():
            for tex in cat.values():
                return tex
        return None

    @property
    def categories(self) -> list[str]:
        """Sorted list of discovered category names."""
        return sorted(self.textures.keys())

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _create_placeholder_structure(self) -> None:
        """
        Create the expected folder layout when assets/ is missing.
        The game will still boot; players will see untextured blocks.
        """
        expected = ["brick", "grass", "roof", "tiles", "wood"]
        for name in expected:
            (self.assets_root / name).mkdir(parents=True, exist_ok=True)
            self.textures[name] = {}
        print(f"[AssetLoader] Created empty folders: {expected}")