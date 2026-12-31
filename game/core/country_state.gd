class_name CountryState
extends RefCounted

var country_id: String
var display_name: String

func _init(p_country_id: String, p_display_name: String) -> void:
    country_id = p_country_id
    display_name = p_display_name

func is_valid() -> bool:
    return not country_id.is_empty() and not display_name.strip_edges().is_empty()
