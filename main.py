"""
VoxelCraft - A Modular Minecraft-Style Voxel Game
==================================================
Architecture Overview:
  AssetLoader     ──▶  loads all textures from assets/ once at startup
       │
       ▼
  VoxelManager    ──▶  owns chunk data, handles block placement/removal via raycasting
       │
  InventoryUI     ──▶  reads AssetLoader, renders scrollable grid of texture buttons
       │                sets global_active_texture on click
       ▼
  PlayerController ──▶  reads global_active_texture, drives movement, toggles InventoryUI

  GameApp (main)   ──▶  wires everything together, owns the Ursina app loop
"""

from ursina import Ursina, window, color
from asset_loader import AssetLoader
from voxel_manager import VoxelManager
from inventory_ui import InventoryUI
from player_controller import PlayerController

# ── Global shared state ────────────────────────────────────────────────────────
global_active_texture = None   # set by InventoryUI, read by PlayerController


def main():
    app = Ursina(
        title="VoxelCraft",
        borderless=False,
        fullscreen=False,
        development_mode=False,   # disables hot-reload overhead in prod
    )

    window.color = color.rgb(135, 206, 235)   # sky blue background

    # ── 1. Load every texture once ────────────────────────────────────────────
    asset_loader = AssetLoader(assets_root="assets")
    asset_loader.scan_and_load()

    # ── 2. Build the world ────────────────────────────────────────────────────
    voxel_manager = VoxelManager(asset_loader=asset_loader)
    voxel_manager.generate_flat_chunk(width=16, depth=16)

    # ── 3. Build the inventory UI (hidden by default) ─────────────────────────
    inventory_ui = InventoryUI(asset_loader=asset_loader)

    # ── 4. Create the player (links to inventory & voxel manager) ─────────────
    player = PlayerController(
        voxel_manager=voxel_manager,
        inventory_ui=inventory_ui,
    )

    app.run()


if __name__ == "__main__":
    main()