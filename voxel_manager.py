"""
voxel_manager.py
────────────────
VoxelManager owns the block world.

Responsibilities
    • Generate a flat starter chunk on boot
    • Place a new block on left-click (using the active texture from InventoryUI)
    • Destroy an existing block on right-click
    • Maintain a position → Block mapping for fast lookup

Block is a thin Ursina Entity subclass; VoxelManager is the authority that
creates and destroys them.  PlayerController calls ``place_block`` /
``destroy_block`` after performing its own raycast.
"""

from ursina import Entity, color, Vec3, raycast, mouse
from ursina import BoxCollider
from asset_loader import AssetLoader


class Block(Entity):
    """
    A single voxel in the world.

    Inherits from Entity so Ursina handles its rendering automatically.
    The ``category`` attribute lets the UI know which brush was used.
    """

    def __init__(self, position: Vec3, texture, category: str = "unknown"):
        super().__init__(
            model="cube",
            texture=texture,
            position=position,
            collider="box",         # needed for raycasting hits
            color=color.white,
        )
        self.category = category

    # Convenience ---------------------------------------------------------------
    def __repr__(self) -> str:
        return f"<Block pos={self.position} cat={self.category}>"


class VoxelManager:
    """
    Manages the voxel world: chunk generation, placement, and removal.

    Parameters
    ----------
    asset_loader : AssetLoader
        Fully loaded asset catalogue.
    """

    # Face-normal → neighbour offset mapping (for adjacency placement)
    FACE_NORMALS: dict[str, Vec3] = {
        "top":    Vec3(0,  1,  0),
        "bottom": Vec3(0, -1,  0),
        "left":   Vec3(-1, 0,  0),
        "right":  Vec3( 1, 0,  0),
        "front":  Vec3(0,  0,  1),
        "back":   Vec3(0,  0, -1),
    }

    def __init__(self, asset_loader: AssetLoader):
        self.asset_loader = asset_loader
        # position (as tuple) → Block entity
        self._blocks: dict[tuple, Block] = {}

    # ── World generation ───────────────────────────────────────────────────────

    def generate_flat_chunk(self, width: int = 16, depth: int = 16) -> None:
        """
        Lay a flat ground plane of grass blocks.

        Width and depth are block counts; y is fixed at 0.
        """
        default_tex = (
            self.asset_loader.first_texture("grass")
            or self.asset_loader.default_texture()
        )
        category = "grass" if self.asset_loader.first_texture("grass") else "default"

        print(f"[VoxelManager] Generating {width}×{depth} flat chunk …")
        for x in range(width):
            for z in range(depth):
                pos = Vec3(x, 0, z)
                self._spawn_block(pos, default_tex, category)
        print(f"[VoxelManager] Chunk ready – {len(self._blocks)} blocks.")

    # ── Block lifecycle ────────────────────────────────────────────────────────

    def place_block(
        self,
        hit_info,
        texture,
        category: str = "unknown",
    ) -> "Block | None":
        """
        Place a block adjacent to the face that was hit by a raycast.

        Parameters
        ----------
        hit_info : HitInfo
            Result of ``ursina.raycast()``.  Must have ``.entity`` and
            ``.normal`` populated.
        texture : Texture
            The texture to apply to the new block.
        category : str
            Human-readable category name for the texture.

        Returns the new Block, or None if placement was invalid.
        """
        if not hit_info.hit:
            return None
        if not isinstance(hit_info.entity, Block):
            return None

        # Round normal to nearest integer direction
        normal = Vec3(
            round(hit_info.normal.x),
            round(hit_info.normal.y),
            round(hit_info.normal.z),
        )
        new_pos = hit_info.entity.position + normal
        key = self._key(new_pos)

        if key in self._blocks:
            return None   # already occupied

        block = self._spawn_block(new_pos, texture, category)
        print(f"[VoxelManager] Placed {block}")
        return block

    def destroy_block(self, hit_info) -> bool:
        """
        Destroy the block that was hit by a raycast.

        Returns True if a block was removed, False otherwise.
        """
        if not hit_info.hit:
            return False
        if not isinstance(hit_info.entity, Block):
            return False

        key = self._key(hit_info.entity.position)
        if key in self._blocks:
            del self._blocks[key]
        hit_info.entity.enabled = False   # hide immediately
        hit_info.entity.disable()
        print(f"[VoxelManager] Destroyed block at {hit_info.entity.position}")
        return True

    def block_at(self, position: Vec3) -> "Block | None":
        """Return the Block at ``position``, or None."""
        return self._blocks.get(self._key(position))

    # ── Internal ───────────────────────────────────────────────────────────────

    def _spawn_block(self, pos: Vec3, texture, category: str) -> Block:
        block = Block(position=pos, texture=texture, category=category)
        self._blocks[self._key(pos)] = block
        return block

    @staticmethod
    def _key(pos: Vec3) -> tuple:
        return (round(pos.x), round(pos.y), round(pos.z))