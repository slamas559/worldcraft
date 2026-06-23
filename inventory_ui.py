"""
inventory_ui.py
───────────────
InventoryUI renders a scrollable grid of all textures discovered by
AssetLoader, grouped by category.  It:

    • Is hidden by default; toggled by PlayerController on 'E' / 'Tab'
    • Unlocks the mouse when opened so the player can click icons
    • Sets the module-level ``global_active_texture`` when an icon is clicked
    • Auto-calculates grid positions – no manual layout needed when new
      asset folders are added

Layout anatomy (screen-space, y-up):
    ┌─────────────────────────────────────────────────┐
    │  INVENTORY                          [×]  close   │  ← header_bg
    ├─────────────────────────────────────────────────┤
    │  ▌ grass                                        │  ← category label
    │  [img][img][img][img][img]                      │  ← icon row
    │  ▌ brick                                        │
    │  [img][img][img]                                │
    │  …                                              │
    └─────────────────────────────────────────────────┘  ← scroll_container
"""

import math
import importlib

from ursina import (
    Entity, Button, Text, camera, color, mouse, Vec2, Vec3, Texture,
    held_keys, destroy,
)
from ursina.prefabs.first_person_controller import FirstPersonController

# Module-level shared state written by UI, read by PlayerController
global_active_texture: Texture | None = None
global_active_category: str = ""


# ── Layout constants ───────────────────────────────────────────────────────────
PANEL_W      = 0.80        # fraction of screen width
PANEL_H      = 0.80        # fraction of screen height
ICON_SIZE    = 0.07        # each icon's width/height in UI units
ICON_GAP     = 0.01        # gap between icons
ICONS_PER_ROW = 8          # icons before wrapping to next row
CAT_LABEL_H  = 0.05        # height reserved for each category heading
PADDING      = 0.03        # inner padding from panel edge


class InventoryUI:
    """
    Scrollable, grid-based inventory panel.

    Parameters
    ----------
    asset_loader : AssetLoader
        Loaded asset catalogue (must have called ``scan_and_load()``).
    """

    def __init__(self, asset_loader):
        self.asset_loader = asset_loader
        self.visible = False
        self._icon_entities: list[Entity] = []

        # Root anchor (always present; children are parented to it)
        self.root = Entity(
            parent=camera.ui,
            enabled=False,            # hidden until toggled
        )

        self._build_panel()
        self._populate_icons()

    # ── Public API ─────────────────────────────────────────────────────────────

    def toggle(self, player_controller=None) -> None:
        """Show or hide the inventory; unlock/lock mouse accordingly."""
        self.visible = not self.visible
        self.root.enabled = self.visible

        if self.visible:
            mouse.locked = False
            mouse.visible = True
            if player_controller:
                player_controller.enabled = False    # freeze movement
        else:
            mouse.locked = True
            mouse.visible = False
            if player_controller:
                player_controller.enabled = True     # restore movement

    @property
    def active_texture(self) -> Texture | None:
        return global_active_texture

    @property
    def active_category(self) -> str:
        return global_active_category

    # ── Panel construction ─────────────────────────────────────────────────────

    def _build_panel(self) -> None:
        """Create the background panel and header bar."""
        # Semi-transparent dark backdrop
        self.panel_bg = Entity(
            parent=self.root,
            model="quad",
            color=color.rgba(15, 15, 20, 220),
            scale=(PANEL_W, PANEL_H),
            position=(0, 0, 0),
        )

        # Header bar
        header_h = 0.06
        Entity(
            parent=self.root,
            model="quad",
            color=color.rgba(30, 30, 50, 240),
            scale=(PANEL_W, header_h),
            position=(0, PANEL_H / 2 - header_h / 2, -0.01),
        )

        # Title text
        Text(
            parent=self.root,
            text="⬛  INVENTORY",
            position=(-PANEL_W / 2 + PADDING, PANEL_H / 2 - header_h / 2),
            scale=1.2,
            color=color.rgb(200, 220, 255),
            z=-0.02,
        )

        # Close button
        close_btn = Button(
            parent=self.root,
            text="✕",
            scale=(0.04, 0.04),
            position=(PANEL_W / 2 - 0.04, PANEL_H / 2 - header_h / 2, -0.02),
            color=color.rgba(180, 60, 60, 200),
            text_color=color.white,
            highlight_color=color.rgba(220, 80, 80, 230),
        )
        close_btn.on_click = lambda: self.toggle()

        # Scroll viewport (clips content visually via panel boundary)
        scroll_h = PANEL_H - header_h - PADDING
        self.scroll_origin = Entity(
            parent=self.root,
            position=(
                -PANEL_W / 2 + PADDING,
                PANEL_H / 2 - header_h - PADDING,
                -0.01,
            ),
        )

        # Scroll state
        self._scroll_y = 0.0
        self._max_scroll = 0.0          # set after icons are laid out

    # ── Icon grid ──────────────────────────────────────────────────────────────

    def _populate_icons(self) -> None:
        """
        Iterate over every loaded texture and create a clickable Button for it.

        Icons are placed in rows of ``ICONS_PER_ROW``, with a category label
        before each group.  Grid positions are calculated purely from indices –
        adding a new asset folder requires no code change.
        """
        cursor_y = 0.0    # tracks downward progress (negative = down)

        for category in self.asset_loader.categories:
            textures = self.asset_loader.textures[category]
            if not textures:
                continue

            # ── Category label ──────────────────────────────────────────
            Text(
                parent=self.scroll_origin,
                text=f"▌ {category.upper()}",
                position=(0, cursor_y, -0.01),
                scale=0.9,
                color=color.rgb(160, 200, 255),
            )
            cursor_y -= CAT_LABEL_H

            # ── Icon row(s) ─────────────────────────────────────────────
            for idx, (tex_name, texture) in enumerate(textures.items()):
                col = idx % ICONS_PER_ROW
                row = idx // ICONS_PER_ROW

                x = col * (ICON_SIZE + ICON_GAP)
                y = cursor_y - row * (ICON_SIZE + ICON_GAP)

                btn = self._make_icon(
                    parent=self.scroll_origin,
                    texture=texture,
                    category=category,
                    name=tex_name,
                    position=Vec3(x + ICON_SIZE / 2, y - ICON_SIZE / 2, -0.01),
                )
                self._icon_entities.append(btn)

            # Advance cursor past all rows used by this category
            rows_used = math.ceil(len(textures) / ICONS_PER_ROW)
            cursor_y -= rows_used * (ICON_SIZE + ICON_GAP) + CAT_LABEL_H * 0.5

        # Store max scroll distance
        self._max_scroll = abs(cursor_y)

    def _make_icon(
        self,
        parent: Entity,
        texture: Texture,
        category: str,
        name: str,
        position: Vec3,
    ) -> Button:
        """
        Create a single texture icon Button.

        Clicking it sets the global active texture and highlights the selection.
        """
        btn = Button(
            parent=parent,
            model="quad",
            texture=texture,
            scale=(ICON_SIZE, ICON_SIZE),
            position=position,
            color=color.white,
            highlight_color=color.rgba(255, 255, 180, 230),
            pressed_color=color.rgba(200, 255, 200, 255),
        )

        # Tooltip label below icon
        Text(
            parent=btn,
            text=name,
            position=(0, -0.6, -0.01),
            scale=0.6,
            color=color.rgba(200, 200, 200, 180),
            origin=(0, 0),
        )

        # Capture loop variables in closure
        _texture  = texture
        _category = category
        _name     = name
        _btn      = btn

        def on_icon_click():
            global global_active_texture, global_active_category
            global_active_texture  = _texture
            global_active_category = _category
            print(f"[InventoryUI] Selected  {_category}/{_name}")
            self._highlight_selected(_btn)

        btn.on_click = on_icon_click
        return btn

    # ── Selection highlight ────────────────────────────────────────────────────

    def _highlight_selected(self, selected_btn: Button) -> None:
        """Put a coloured border on the active icon; clear others."""
        for btn in self._icon_entities:
            btn.color = color.white
        selected_btn.color = color.rgba(120, 220, 120, 255)

    # ── Scrolling ─────────────────────────────────────────────────────────────

    def scroll(self, delta: float) -> None:
        """
        Shift the scroll container vertically.

        ``delta`` is positive to scroll down (content moves up).
        Called by PlayerController when the scroll wheel moves while
        the inventory is open.
        """
        scroll_speed = 0.03
        self._scroll_y = max(
            0.0,
            min(self._max_scroll, self._scroll_y + delta * scroll_speed),
        )
        self.scroll_origin.y = (
            self.panel_bg.y + self.root.y    # panel top
            + (PANEL_H / 2)                  # to top edge
            - 0.06                            # header height
            - PADDING
            - self._scroll_y                  # apply scroll offset
        )