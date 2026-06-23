"""
player_controller.py
────────────────────
PlayerController wraps Ursina's ``FirstPersonController`` and adds:

    • Inventory toggle on 'E' or 'Tab'
    • Left-click  → place block (active texture from InventoryUI)
    • Right-click → destroy block
    • Scroll wheel → scroll inventory when open / cycle hotbar when closed
    • HUD overlay showing the currently selected texture name

The raycasting origin is the camera (first-person crosshair).
"""

from ursina import (
    camera, mouse, raycast, color, Vec3, Text, Entity,
    held_keys, time,
)
from ursina.prefabs.first_person_controller import FirstPersonController

from voxel_manager import VoxelManager, Block
from inventory_ui import InventoryUI
import inventory_ui as inv_module    # for global_active_texture


# How far the player can reach
REACH = 6


class PlayerController(FirstPersonController):
    """
    First-person player that integrates with VoxelManager and InventoryUI.

    Parameters
    ----------
    voxel_manager : VoxelManager
    inventory_ui  : InventoryUI
    """

    def __init__(self, voxel_manager: VoxelManager, inventory_ui: InventoryUI):
        super().__init__(
            position=Vec3(8, 2, 8),      # spawn above the chunk centre
            speed=6,
            jump_height=2,
            gravity=0.8,
        )
        self.voxel_manager = voxel_manager
        self.inventory_ui  = inventory_ui

        # Pick the first available texture as the default brush
        self._init_default_texture()

        # HUD
        self._build_hud()

        # Debounce timers (prevent multi-action per key press)
        self._place_cooldown   = 0.0
        self._destroy_cooldown = 0.0
        self._toggle_cooldown  = 0.0
        COOLDOWN = 0.2

    # ── Init helpers ───────────────────────────────────────────────────────────

    def _init_default_texture(self) -> None:
        loader = self.inventory_ui.asset_loader
        default = loader.default_texture()
        if default:
            inv_module.global_active_texture  = default
            # Find its category
            for cat, textures in loader.textures.items():
                if default in textures.values():
                    inv_module.global_active_category = cat
                    break

    def _build_hud(self) -> None:
        """Create the crosshair and active-texture label."""
        # Crosshair
        self.crosshair = Text(
            text="+",
            position=(0, 0),
            origin=(0, 0),
            color=color.rgba(255, 255, 255, 200),
            scale=2,
            parent=camera.ui,
        )

        # Active texture label (bottom-centre)
        self.hud_label = Text(
            text="",
            position=(0, -0.42),
            origin=(0, 0),
            color=color.rgba(230, 230, 230, 220),
            scale=1.1,
            parent=camera.ui,
            background=True,
        )
        self._refresh_hud()

    # ── Per-frame update ───────────────────────────────────────────────────────

    def update(self) -> None:
        """Called every frame by Ursina."""
        dt = time.dt

        # Cool-down timers
        self._place_cooldown   = max(0.0, self._place_cooldown   - dt)
        self._destroy_cooldown = max(0.0, self._destroy_cooldown - dt)
        self._toggle_cooldown  = max(0.0, self._toggle_cooldown  - dt)

        # Toggle inventory (E or Tab)
        if self._toggle_cooldown == 0.0:
            if held_keys["e"] or held_keys["tab"]:
                self._toggle_cooldown = 0.3
                self.inventory_ui.toggle(player_controller=self)

        # Block interaction – only when inventory is closed
        if not self.inventory_ui.visible:
            self._handle_block_interaction()
            # Call parent movement logic
            super().update()

        self._refresh_hud()

    def _handle_block_interaction(self) -> None:
        """Raycast from camera and place / destroy blocks."""
        hit = raycast(
            origin=camera.world_position,
            direction=camera.forward,
            distance=REACH,
            ignore=(self,),     # don't hit ourselves
        )

        # Left mouse → place block
        if mouse.left and self._place_cooldown == 0.0:
            self._place_cooldown = 0.25
            texture  = inv_module.global_active_texture
            category = inv_module.global_active_category
            if texture:
                self.voxel_manager.place_block(hit, texture, category)

        # Right mouse → destroy block
        if mouse.right and self._destroy_cooldown == 0.0:
            self._destroy_cooldown = 0.25
            self.voxel_manager.destroy_block(hit)

        # Scroll wheel – cycle through textures (optional hotbar feel)
        # (full hotbar implementation omitted for brevity; see scroll below)

    # ── Scroll wheel ───────────────────────────────────────────────────────────

    def input(self, key: str) -> None:
        """Handle scroll events."""
        if self.inventory_ui.visible:
            if key == "scroll up":
                self.inventory_ui.scroll(-1)
            elif key == "scroll down":
                self.inventory_ui.scroll(1)
        else:
            # When inventory is closed, scroll cycles through categories
            if key in ("scroll up", "scroll down"):
                self._cycle_category(direction=1 if key == "scroll down" else -1)

    def _cycle_category(self, direction: int) -> None:
        """Cycle through loaded categories and pick the first texture in each."""
        loader     = self.inventory_ui.asset_loader
        categories = loader.categories
        if not categories:
            return

        current = inv_module.global_active_category
        try:
            idx = categories.index(current)
        except ValueError:
            idx = 0

        new_idx  = (idx + direction) % len(categories)
        new_cat  = categories[new_idx]
        new_tex  = loader.first_texture(new_cat)

        if new_tex:
            inv_module.global_active_texture  = new_tex
            inv_module.global_active_category = new_cat
            print(f"[PlayerController] Switched category → {new_cat}")

    # ── HUD refresh ────────────────────────────────────────────────────────────

    def _refresh_hud(self) -> None:
        cat = inv_module.global_active_category or "none"
        self.hud_label.text = f"[{cat}]  scroll to switch  •  E = inventory"