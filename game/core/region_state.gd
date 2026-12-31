class_name RegionState
extends RefCounted

enum Terrain {
    PLAINS,
    HIGHLANDS,
    MOUNTAINS,
}

var region_id: String
var terrain: Terrain
var area_value: float
var owner_id: String = ""

func _init(p_region_id: String, p_terrain: Terrain, p_area_value: float) -> void:
    region_id = p_region_id
    terrain = p_terrain
    area_value = p_area_value

func is_valid() -> bool:
    return not region_id.is_empty() and terrain in Terrain.values() and is_finite(area_value) and area_value > 0.0

func to_dictionary() -> Dictionary:
    return {
        "region_id": region_id,
        "terrain": terrain,
        "area_value": area_value,
        "owner_id": owner_id,
    }
