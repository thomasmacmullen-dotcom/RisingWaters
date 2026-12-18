"""Limited-use expedition equipment, independent of the graphics engine."""
from enum import Enum
from types import MappingProxyType


class EquipmentKind(Enum):
    JACKET = "Life Jacket"
    FINS = "Swim Fins"
    RAFT = "Emergency Raft"
    ANCHOR = "Sea Anchor"
    STORM_KIT = "Storm Kit"


EQUIPMENT_KEYS = MappingProxyType(dict(zip(("5", "6", "7", "8", "9"), EquipmentKind)))
STARTING_STOCK = MappingProxyType({kind: 1 for kind in EquipmentKind})
EQUIPMENT_COST = 1
MAX_FLOTATION = 4
EQUIPMENT_HINTS = MappingProxyType({
    EquipmentKind.JACKET: "+1 flotation; equip crew now",
    EquipmentKind.FINS: "Swim for 1 AP this turn",
    EquipmentKind.RAFT: "+2 flotation for a swimmer",
    EquipmentKind.ANCHOR: "Hold against drift and Manta",
    EquipmentKind.STORM_KIT: "Storm / Leviathan protection",
})
